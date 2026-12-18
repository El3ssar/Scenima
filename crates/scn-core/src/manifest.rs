use crate::{Error, Result};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, HashSet};
use uuid::Uuid;

pub(crate) const VERSION: u64 = 1;

// Field declaration order is the canonical JSON key order.
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Manifest {
    pub assets: BTreeMap<String, String>,
    pub deck_id: Uuid,
    pub format: String,
    pub slides: Vec<Slide>,
    pub title: String,
    pub version: u64,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Slide {
    pub class: String,
    pub file: String,
    pub id: String,
}

pub(crate) fn check_path(path: &str) -> Result<()> {
    if path.contains(['\\', '\0']) || path.split('/').any(|p| matches!(p, "" | "." | "..")) {
        return Err(Error::Invalid(format!("unsafe path {path:?}")));
    }
    Ok(())
}

pub(crate) fn check_ids<'a>(slides: impl Iterator<Item = &'a Slide>) -> Result<()> {
    let mut ids = HashSet::new();
    for slide in slides {
        let id = &slide.id;
        if id.is_empty()
            || !id
                .bytes()
                .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == b'_')
        {
            return Err(Error::Invalid(format!("invalid slide id {id:?}")));
        }
        if !ids.insert(id) {
            return Err(Error::Invalid(format!("duplicate slide id {id}")));
        }
    }
    Ok(())
}

impl Manifest {
    pub(crate) fn parse(bytes: &[u8]) -> Result<Self> {
        // Report future versions before assuming their schema is the same.
        #[derive(Deserialize)]
        struct Header {
            version: u64,
        }
        let header: Header = serde_json::from_slice(bytes)?;
        if header.version > VERSION {
            return Err(Error::Newer(header.version));
        }
        let manifest: Self = serde_json::from_slice(bytes)?;
        if manifest.format != "scn" {
            return Err(Error::Invalid("expected scn format".into()));
        }
        check_ids(manifest.slides.iter())?;
        for logical in manifest.assets.keys() {
            check_path(logical)?;
        }
        Ok(manifest)
    }
}

pub(crate) fn slide_classes(source: &str) -> Result<Vec<String>> {
    let mut parser = tree_sitter::Parser::new();
    parser
        .set_language(&tree_sitter_python::LANGUAGE.into())
        .map_err(|e| Error::Invalid(e.to_string()))?;
    let tree = parser
        .parse(source, None)
        .ok_or_else(|| Error::Invalid("cannot parse slide".into()))?;
    let mut cursor = tree.walk();
    let mut classes = Vec::new();
    for node in tree.root_node().named_children(&mut cursor) {
        let class = node.child_by_field_name("definition").unwrap_or(node);
        if class.kind() != "class_definition" {
            continue;
        }
        let Some(bases) = class.child_by_field_name("superclasses") else {
            continue;
        };
        let mut walk = bases.walk();
        let mut args = bases.named_children(&mut walk).filter(|n| !n.is_extra());
        if let Some(base) = args.next()
            && &source[base.byte_range()] == "Slide"
            && args.next().is_none()
            && let Some(name) = class.child_by_field_name("name")
        {
            classes.push(source[name.byte_range()].to_owned());
        }
    }
    Ok(classes)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_top_level_slide_classes() {
        let code = "s = '''\nclass Fake(Slide): pass\n'''\nclass Other(Base):\n    class Nested(Slide): pass\n@decorator\nclass Real(\n Slide,\n): pass\nclass Second(Slide): pass";
        assert_eq!(slide_classes(code).unwrap(), ["Real", "Second"]);
    }
}
