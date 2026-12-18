use anyhow::Result;
use clap::{ArgMatches, Command, arg, value_parser};
use std::path::PathBuf;

pub fn parse() -> ArgMatches {
    Command::new("scenima")
        .version(env!("CARGO_PKG_VERSION"))
        .args_conflicts_with_subcommands(true)
        .arg(arg!(--automation <SCRIPT>).conflicts_with("list-displays"))
        .arg(arg!(--"list-displays"))
        .subcommand(
            Command::new("export")
                .about("Export a trusted deck to a self-contained HTML file")
                .arg(arg!(<DECK>).value_parser(value_parser!(PathBuf)))
                .arg(
                    arg!(--html <OUT>)
                        .required(true)
                        .value_parser(value_parser!(PathBuf)),
                )
                .arg(arg!(--home <HOME>).value_parser(value_parser!(PathBuf))),
        )
        .get_matches()
}

pub fn export(args: &ArgMatches) -> Result<()> {
    let deck = args.get_one::<PathBuf>("DECK").unwrap();
    let output = args.get_one::<PathBuf>("html").unwrap();
    let home = match args.get_one::<PathBuf>("home") {
        Some(path) => path.clone(),
        None => scn_runtime::home()?,
    };
    let report = scn_export::export_html(deck, output, &home)?;
    println!("{}", serde_json::to_string(&report)?);
    Ok(())
}
