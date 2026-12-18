use std::{
    env,
    ffi::{OsStr, OsString},
    io::{Read, Seek},
    os::unix::ffi::OsStringExt,
    process::{Command, Stdio},
    sync::LazyLock,
    thread,
    time::{Duration, Instant},
};

/// On Unix, Command uses the child's PATH for executable lookup as well.
pub(crate) fn command(program: impl AsRef<OsStr>) -> Command {
    static PATH: LazyLock<Option<OsString>> = LazyLock::new(|| {
        login_path(
            env::var_os("SHELL").as_deref(),
            env::var_os("PATH"),
            Duration::from_secs(5),
        )
    });
    let mut command = Command::new(program);
    if let Some(path) = PATH.as_ref() {
        command.env("PATH", path);
    }
    command
}

fn login_path(
    shell: Option<&OsStr>,
    inherited: Option<OsString>,
    timeout: Duration,
) -> Option<OsString> {
    let Some(login) = shell.and_then(|shell| shell_path(shell, timeout)) else {
        return inherited;
    };
    let mut entries: Vec<_> = env::split_paths(&login).collect();
    if let Some(path) = inherited {
        for entry in env::split_paths(&path) {
            if !entries.contains(&entry) {
                entries.push(entry);
            }
        }
    }
    env::join_paths(entries).ok()
}

fn shell_path(shell: &OsStr, timeout: Duration) -> Option<OsString> {
    // A pipe can fill before the shell exits or stay open in a background job.
    let mut output = tempfile::tempfile().ok()?;
    let deadline = Instant::now() + timeout;
    let mut child = Command::new(shell)
        .args(["-l", "-c", r#"printf %s "$PATH""#])
        .stdin(Stdio::null())
        .stdout(output.try_clone().ok()?)
        .stderr(Stdio::null())
        .spawn()
        .ok()?;
    loop {
        match child.try_wait() {
            Ok(Some(status)) => {
                if !status.success() {
                    return None;
                }
                break;
            }
            Ok(None) if Instant::now() < deadline => {
                thread::sleep(Duration::from_millis(10).min(deadline - Instant::now()));
            }
            _ => {
                let _ = child.kill();
                let _ = child.wait();
                return None;
            }
        }
    }
    output.rewind().ok()?;
    let mut bytes = Vec::new();
    output.read_to_end(&mut bytes).ok()?;
    if bytes.is_empty() || bytes.contains(&0) {
        return None;
    }
    Some(OsString::from_vec(bytes))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{fs, os::unix::fs::PermissionsExt};

    fn with_shell(script: &str, timeout: Duration) -> OsString {
        let dir = tempfile::tempdir().unwrap();
        let shell = dir.path().join("shell");
        fs::write(&shell, format!("#!/bin/sh\n{script}\n")).unwrap();
        fs::set_permissions(&shell, fs::Permissions::from_mode(0o700)).unwrap();
        login_path(
            Some(shell.as_os_str()),
            Some("/bin:/usr/bin".into()),
            timeout,
        )
        .unwrap()
    }

    #[test]
    fn login_entries_come_first_and_inherited_entries_are_added_once() {
        let script = r#"
            [ "$1" = -l ] && [ "$2" = -c ] && [ "$3" = 'printf %s "$PATH"' ] || exit 1
            PATH='/my tools:/usr/bin:/tex'
            exec /bin/sh -c "$3"
        "#;
        assert_eq!(
            with_shell(script, Duration::from_secs(5)),
            "/my tools:/usr/bin:/tex:/bin"
        );
    }

    #[test]
    fn absent_or_unsuccessful_shell_preserves_inherited_path() {
        let timeout = Duration::from_secs(5);
        let inherited = Some(OsString::from("/bin:/usr/bin"));
        for shell in [None, Some(OsStr::new("/no/such/shell"))] {
            assert_eq!(login_path(shell, inherited.clone(), timeout), inherited);
        }
        for script in ["exit 0", "printf /partial; exit 1"] {
            assert_eq!(with_shell(script, timeout), "/bin:/usr/bin");
        }
    }

    #[test]
    fn timeout_discards_partial_output() {
        let start = Instant::now();
        let path = with_shell(
            "printf /partial; exec /bin/sleep 5",
            Duration::from_millis(100),
        );
        assert_eq!(path, "/bin:/usr/bin");
        assert!(start.elapsed() < Duration::from_secs(4));
    }
}
