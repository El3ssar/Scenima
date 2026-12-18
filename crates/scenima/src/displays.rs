use gpui::{App, DisplayId, Window};
use serde_json::{Value, json};

pub fn list(cx: &App) {
    let primary = cx.primary_display().map(|d| d.id());
    let displays=cx.displays().into_iter().map(|d|{
        let size=d.bounds().size;
        json!({"id":u64::from(d.id()),"width":size.width.as_f32(),"height":size.height.as_f32(),"primary":Some(d.id())==primary})
    }).collect();
    println!("{}", Value::Array(displays));
}

pub fn fullscreen(target: DisplayId, window: &Window, cx: &App) -> Option<Value> {
    let d = window.display(cx)?;
    let size = window.bounds().size;
    (d.id()==target && size==d.bounds().size && (window.is_fullscreen()||window.is_simple_fullscreen())).then(||json!({
        "event":"present_started","fullscreen":true,"display":u64::from(target),"width":size.width.as_f32(),"height":size.height.as_f32()
    }))
}
