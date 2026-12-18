use crate::Error;
use serde_json::{Value, json};

pub fn request(id: u64, method: &str, params: Value) -> String {
    let mut line = json!({"jsonrpc":"2.0","id":id,"method":method,"params":params}).to_string();
    line.push('\n');
    line
}

pub fn reply(id: u64, line: &str) -> Result<Value, Error> {
    let mut msg: Value = serde_json::from_str(line).map_err(|e| Error::Protocol(e.to_string()))?;
    if !line.ends_with('\n') || msg["jsonrpc"] != "2.0" || msg["id"] != id {
        return Err(Error::Protocol(format!(
            "expected JSON-RPC 2.0 response for request {id}"
        )));
    }
    match (msg.get("result"), msg.get("error")) {
        (Some(_), None) => return Ok(msg["result"].take()),
        (None, Some(err)) => {
            if let (Some(code), Some(message)) = (err["code"].as_i64(), err["message"].as_str()) {
                return Err(Error::Worker {
                    code,
                    message: message.to_owned(),
                });
            }
        }
        _ => {}
    }
    Err(Error::Protocol(
        "expected exactly one result or valid error".into(),
    ))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn one_line_per_request() {
        let line = request(3, "ping", json!({"text":"a\nb"}));
        assert_eq!(line.lines().count(), 1);
        assert!(line.ends_with('\n'));
        assert_eq!(
            serde_json::from_str::<Value>(&line).unwrap(),
            json!({"jsonrpc":"2.0","method":"ping","id":3,"params":{"text":"a\nb"}})
        );
    }

    #[test]
    fn distinguishes_errors_from_broken_protocol() {
        let mut msg = json!({"jsonrpc":"2.0","id":2,"result":null});
        assert_eq!(reply(2, &format!("{msg}\n")).unwrap(), Value::Null);
        assert!(reply(1, &format!("{msg}\n")).is_err());
        assert!(reply(2, &msg.to_string()).is_err());
        msg["error"] = json!({"code":-32601,"message":"unknown"});
        assert!(matches!(
            reply(2, &format!("{msg}\n")),
            Err(Error::Protocol(_))
        ));
        msg.as_object_mut().unwrap().remove("result");
        assert!(matches!(
            reply(2, &format!("{msg}\n")),
            Err(Error::Worker { .. })
        ));
        for bad in [
            "garbage\n",
            "{}\n",
            "{\"jsonrpc\":\"1.0\",\"id\":2,\"result\":0}\n",
        ] {
            assert!(matches!(reply(2, bad), Err(Error::Protocol(_))));
        }
    }
}
