use crate::{Error, Report};
use base64::{prelude::BASE64_STANDARD, write::EncoderWriter};
use scn_runtime::render::RenderedSlide;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::{
    fs::File,
    io::{self, BufWriter, Write},
    path::Path,
};
use tempfile::NamedTempFile;

// Keep the worker's complete step descriptors, excluding private speaker notes.
#[derive(Deserialize, Serialize)]
pub(crate) struct Slide {
    id: String,
    title: String,
    #[serde(default)]
    back_to_opening: bool,
    steps: Vec<Value>,
}

pub(crate) fn write(
    path: &Path,
    title: &str,
    mut slides: Vec<Slide>,
    rendered: &[RenderedSlide],
) -> Result<Report, Error> {
    if slides.len() != rendered.len()
        || slides.iter().zip(rendered).any(|(slide, clips)| {
            slide.id != clips.id
                || !slide
                    .steps
                    .iter()
                    .map(|s| s["name"].as_str())
                    .eq(clips.steps.iter().map(|s| Some(s.name.as_str())))
        })
    {
        return Err(Error::StepsChanged);
    }

    for (slide, clips) in slides.iter_mut().zip(rendered) {
        slide.back_to_opening = clips.back_to_opening;
    }

    // A literal </script> closes even an application/json element.
    let table = json!({"title": title, "slides": slides})
        .to_string()
        .replace('<', "\\u003c");
    let temp = NamedTempFile::new_in(path.parent().unwrap_or(Path::new(".")))?;
    let mut out = BufWriter::new(temp.as_file());
    writeln!(
        out,
        r#"<!doctype html>
<meta charset="utf-8">
<title>Scenima</title>
<style>{}</style>
<script type="application/json" id="scenima-deck">{table}</script>
<canvas width="1920" height="1080"></canvas>"#,
        include_str!("player.css")
    )?;
    let mut videos = 0;
    for step in rendered.iter().flat_map(|slide| &slide.steps) {
        write!(
            out,
            r#"<video muted playsinline preload="auto" src="data:video/mp4;base64,"#
        )?;
        let mut encoder = EncoderWriter::new(&mut out, &BASE64_STANDARD);
        io::copy(&mut File::open(&step.clip)?, &mut encoder)?;
        encoder.finish()?;
        drop(encoder);
        writeln!(out, r#""></video>"#)?;
        videos += 1;
    }
    writeln!(out, "<script>{}</script>", include_str!("player.js"))?;
    out.flush()?;
    drop(out);
    let bytes = temp.as_file().metadata()?.len();
    temp.persist(path).map_err(|e| e.error)?;
    Ok(Report {
        path: path.to_owned(),
        bytes,
        videos,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use scn_runtime::render::RenderedStep;
    use std::fs;

    #[test]
    fn inline_data_is_safe_and_matches_clip_order() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("show.html");
        let slides = || {
            serde_json::from_value(json!([{
                "id": "a", "title": "Slide", "notes": {"start": "secret"},
                "steps": [{"name": "start"}, {"name": "end"}]
            }]))
            .unwrap()
        };
        let step = |name: &str| {
            let clip = dir.path().join(name);
            fs::write(&clip, name).unwrap();
            RenderedStep {
                name: name.into(),
                clip,
                frame: Default::default(),
                frame_cached: false,
                clip_cached: false,
            }
        };
        let mut rendered = [RenderedSlide {
            id: "a".into(),
            back_to_opening: true,
            steps: vec![step("start"), step("end")],
        }];
        let title = "</script><script>alert(1)</script>";
        let report = write(&path, title, slides(), &rendered).unwrap();
        let page = fs::read_to_string(&path).unwrap();
        assert_eq!(report.bytes, page.len() as u64);
        assert_eq!(report.videos, 2);
        let tags: Vec<_> = page.split("<video ").skip(1).collect();
        assert_eq!(tags.len(), report.videos);
        for tag in tags {
            assert!(tag.split_once('>').unwrap().0.contains(r#"preload="auto""#));
        }
        assert!(!page.contains(title));
        assert!(!page.contains("secret"));
        let data = page.split_once(r#"id="scenima-deck">"#).unwrap().1;
        let table: Value = serde_json::from_str(data.split_once("</script>").unwrap().0).unwrap();
        assert_eq!(table["title"], title);
        assert_eq!(table["slides"][0]["back_to_opening"], true);
        let clips: Vec<_> = page
            .split("data:video/mp4;base64,")
            .skip(1)
            .map(|s| s.split('"').next().unwrap())
            .collect();
        assert_eq!(clips, ["c3RhcnQ=", "ZW5k"]);

        rendered[0].steps.reverse();
        assert!(matches!(
            write(&path, title, slides(), &rendered),
            Err(Error::StepsChanged)
        ));
        assert_eq!(fs::read_to_string(path).unwrap(), page);
    }
}
