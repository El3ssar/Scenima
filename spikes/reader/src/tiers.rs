use super::{Reader, children, unwrap_parens};
use tree_sitter::Node;

fn reference(node: Node<'_>) -> bool {
    let node = unwrap_parens(node);
    node.kind() == "identifier"
        || (node.kind() == "attribute" && reference(node.child_by_field_name("object").unwrap()))
}

fn arithmetic(node: Node<'_>) -> bool {
    let node = unwrap_parens(node);
    match node.kind() {
        "identifier" | "integer" | "float" => true,
        "unary_operator" | "binary_operator" => {
            matches!(
                node.child_by_field_name("operator").unwrap().kind(),
                "+" | "-" | "*" | "/" | "//" | "%" | "**"
            ) && children(node).all(arithmetic)
        }
        _ => false,
    }
}

impl<'a> Reader<'a> {
    pub(super) fn classify<'t>(&'t self, stmt: Node<'t>) -> (u8, &'t str) {
        if stmt.kind() != "expression_statement" {
            return (3, stmt.kind().trim_end_matches("_statement"));
        }
        let mut values = children(stmt);
        let mut value = unwrap_parens(values.next().unwrap());
        if values.next().is_some() {
            return (3, "tuple");
        }
        let mut valid_target = true;
        let assignment = value.kind() == "assignment";
        if assignment {
            let target = value.child_by_field_name("left").unwrap();
            if matches!(target.kind(), "pattern_list" | "tuple_pattern") {
                return (3, "tuple-assign");
            }
            valid_target = target.kind() == "identifier" || self.on_self(target);
            let Some(rhs) = value.child_by_field_name("right") else {
                return (3, "assign");
            };
            value = unwrap_parens(rhs);
        }
        let callee = match value.kind() {
            "call" => unwrap_parens(value.child_by_field_name("function").unwrap()),
            "attribute" if self.animate(value) => value,
            "augmented_assignment" => return (3, "assign"),
            _ if assignment => return (3, "assign"),
            _ => return (3, value.kind()),
        };
        let name = self.name(callee);
        let tier = if valid_target {
            self.call_tier(value).unwrap_or(3)
        } else {
            3
        };
        (tier, name)
    }

    fn name(&self, callee: Node<'_>) -> &'a str {
        self.text(callee.child_by_field_name("attribute").unwrap_or(callee))
    }

    fn on_self(&self, node: Node<'_>) -> bool {
        node.kind() == "attribute"
            && self.text(unwrap_parens(node.child_by_field_name("object").unwrap())) == "self"
    }

    fn animate(&self, node: Node<'_>) -> bool {
        self.name(node) == "animate" && self.vocab.chain.contains("animate")
    }

    // None means the call itself is outside the vocabulary. A computed
    // argument keeps a known call in tier 2, including earlier chain links.
    fn call_tier(&self, value: Node<'_>) -> Option<u8> {
        let callee = match value.kind() {
            "call" => unwrap_parens(value.child_by_field_name("function")?),
            "attribute" if self.animate(value) => value,
            _ => return None,
        };
        let name = self.name(callee);
        let mut tier = 1;
        if callee.kind() == "identifier" {
            if self.vocab.escape.contains(name) || !self.vocab.functions.contains(name) {
                return None;
            }
        } else if self.on_self(callee) {
            if self.vocab.escape.contains(name) || !self.vocab.methods.contains(name) {
                return None;
            }
        } else if callee.kind() == "attribute" && self.vocab.chain.contains(name) {
            let receiver = unwrap_parens(callee.child_by_field_name("object")?);
            if !reference(receiver) {
                tier = self.call_tier(receiver)?;
            }
        } else {
            return None;
        }
        if let Some(args) = value.child_by_field_name("arguments")
            && (args.kind() != "argument_list" || !children(args).all(|arg| self.literal(arg)))
        {
            tier = 2;
        }
        Some(tier)
    }

    pub(super) fn literal(&self, node: Node<'_>) -> bool {
        let node = unwrap_parens(node);
        match node.kind() {
            "identifier" | "integer" | "float" | "true" | "false" | "none" => true,
            "string" => !self
                .text(node.named_child(0).unwrap())
                .contains(['f', 'F', 't', 'T']),
            "concatenated_string" | "tuple" | "list" | "set" | "dictionary" | "pair" => {
                children(node).all(|item| self.literal(item))
            }
            "keyword_argument" => self.literal(node.child_by_field_name("value").unwrap()),
            "unary_operator" => {
                node.child_by_field_name("operator").unwrap().kind() == "-"
                    && self.literal(node.child_by_field_name("argument").unwrap())
            }
            "binary_operator" => arithmetic(node),
            "attribute" if reference(node) => true,
            "attribute" | "call" => self.call_tier(node) == Some(1),
            _ => false,
        }
    }
}
