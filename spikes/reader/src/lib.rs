//! Static statement coverage for the slide-language spike.
mod tiers;

use serde::{Deserialize, Serialize};
use std::collections::HashSet;
use tree_sitter::{Node, Parser};

#[derive(Deserialize)]
pub struct Vocabulary {
    scopes: HashSet<String>,
    functions: HashSet<String>,
    methods: HashSet<String>,
    chain: HashSet<String>,
    escape: HashSet<String>,
}

#[derive(Debug, Serialize)]
pub struct Statement {
    pub file: String,
    pub line: usize,
    pub tier: u8,
    pub construct: String,
}

struct Reader<'a> {
    source: &'a str,
    vocab: &'a Vocabulary,
}

fn children(node: Node<'_>) -> impl Iterator<Item = Node<'_>> {
    (0..node.named_child_count())
        .filter_map(move |i| node.named_child(i as u32))
        .filter(|child| !child.is_extra())
}

fn unwrap_parens(mut node: Node<'_>) -> Node<'_> {
    while node.kind() == "parenthesized_expression" {
        node = children(node).next().unwrap();
    }
    node
}

impl Vocabulary {
    pub fn statements(&self, file: &str, source: &str) -> Result<Vec<Statement>, String> {
        let mut parser = Parser::new();
        parser
            .set_language(&tree_sitter_python::LANGUAGE.into())
            .map_err(|e| e.to_string())?;
        let tree = parser
            .parse(source, None)
            .ok_or_else(|| format!("Cannot parse {file}"))?;
        if tree.root_node().has_error() {
            return Err(format!("Python syntax error in {file}"));
        }
        let reader = Reader {
            source,
            vocab: self,
        };
        let mut rows = Vec::new();
        reader.visit(tree.root_node(), file, &mut rows);
        rows.sort_by_key(|row| row.line);
        Ok(rows)
    }
}

impl<'a> Reader<'a> {
    fn text(&self, node: Node<'_>) -> &'a str {
        &self.source[node.byte_range()]
    }

    fn visit(&self, node: Node<'_>, file: &str, rows: &mut Vec<Statement>) {
        if node.kind() == "class_definition" {
            for member in children(node.child_by_field_name("body").unwrap()) {
                let method = member.child_by_field_name("definition").unwrap_or(member);
                if method.kind() != "function_definition"
                    || !self
                        .vocab
                        .scopes
                        .contains(self.text(method.child_by_field_name("name").unwrap()))
                {
                    continue;
                }
                for (i, stmt) in children(method.child_by_field_name("body").unwrap()).enumerate() {
                    if stmt.kind() == "pass_statement" || (i == 0 && self.is_docstring(stmt)) {
                        continue;
                    }
                    let (tier, construct) = self.classify(stmt);
                    rows.push(Statement {
                        file: file.into(),
                        line: stmt.start_position().row + 1,
                        tier,
                        construct: construct.into(),
                    });
                }
            }
        }
        // Find nested classes too, without counting nested blocks as method statements.
        for child in children(node) {
            self.visit(child, file, rows);
        }
    }

    fn is_docstring(&self, stmt: Node<'_>) -> bool {
        if stmt.kind() != "expression_statement" || children(stmt).count() != 1 {
            return false;
        }
        let value = unwrap_parens(children(stmt).next().unwrap());
        matches!(value.kind(), "string" | "concatenated_string") && self.literal(value)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::BTreeMap;

    fn read(language: &str, body: &str) -> Vec<Statement> {
        let tables: BTreeMap<String, Vocabulary> =
            toml::from_str(include_str!("../../../tests/risk-spikes/vocabulary.toml")).unwrap();
        let method = if language == "deck" {
            "objects"
        } else {
            "construct"
        };
        let source = format!("class Slide:\n    def {method}(self):\n{body}");
        tables[language].statements("example.py", &source).unwrap()
    }

    #[test]
    fn only_direct_statements_in_scope() {
        let rows = read(
            "deck",
            r#"
        "doc"
        pass
        for x in xs:
            look(x)
        if ok:
            self.play()
        self.a, b = text("a"), text("b")
        self.x = 2
        custom(fn)
        self.run_code(fn)
        self.play(custom(fn))
    def helper(self):
        text("outside")
"#,
        );
        let got: Vec<_> = rows
            .iter()
            .map(|r| (r.line, r.tier, r.construct.as_str()))
            .collect();
        assert_eq!(
            got,
            [
                (6, 3, "for"),
                (8, 3, "if"),
                (10, 3, "tuple-assign"),
                (11, 3, "assign"),
                (12, 3, "custom"),
                (13, 3, "run_code"),
                (14, 2, "play")
            ]
        );
    }

    #[test]
    fn recursive_arguments() {
        let rows = read(
            "deck",
            r#"
        self.x = look(self.a.b.c, at=(-5, W * 2), data={"k": [True, None, {RED}]})
        self.play(show(self.x, time=self.duration * 2))
        text(f"constant")
        formula(**opts)
        look(*items)
        look([x for x in items])
        redrawn(lambda: text("a"))
        self.x.y = text("deep")
"#,
        );
        assert_eq!(
            rows.iter().map(|r| r.tier).collect::<Vec<_>>(),
            [1, 2, 2, 2, 2, 2, 2, 3]
        );
    }

    #[test]
    fn chain_checks_receiver_and_all_arguments() {
        let rows = read(
            "manim",
            r#"
        t = Text("hello").scale(2).to_edge(UP)
        self.play(t.animate.shift(LEFT * 2))
        Text(make()).scale(2)
        Circle().shift(vec()).scale(2)
        Circle().unknown().shift(LEFT)
        Axes().scale(2)
        t.add_updater(fn)
"#,
        );
        assert_eq!(
            rows.iter().map(|r| r.tier).collect::<Vec<_>>(),
            [1, 1, 2, 2, 3, 3, 3]
        );
    }
}
