// A hidden WebView cannot receive mouse-enter events. Only sample the pointer
// while the compact panel exists, using coordinates relative to that panel.
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::Duration;
use tauri::{Emitter, WebviewWindow};
use objc2_app_kit::NSWindow;

static GENERATION: AtomicUsize = AtomicUsize::new(0);

fn inside(x: f64, y: f64, width: f64, height: f64, visible: bool) -> bool {
    // AppKit uses a bottom-left origin. Include the first few points under
    // the camera so users can approach it without reaching the menu bar.
    let lower = if visible { 0. } else { 80. };
    x >= 0. && x <= width && y >= lower && y <= height
}

pub fn track(window: WebviewWindow, compact: bool) {
    let id = GENERATION.fetch_add(1, Ordering::Relaxed) + 1;
    if !compact { return; }
    std::thread::spawn(move || {
        let mut hovered = false;
        while GENERATION.load(Ordering::Relaxed) == id {
            let w = window.clone();
            let (reply, rx) = std::sync::mpsc::channel();
            if window.run_on_main_thread(move || {
                let _ = reply.send(poll(&w, id, hovered));
            }).is_err() { break; }
            match rx.recv() {
                Ok(Some(value)) => hovered = value,
                _ => break,
            }
            std::thread::sleep(Duration::from_millis(80));
        }
    });
}

fn poll(w: &WebviewWindow, id: usize, hovered: bool) -> Option<bool> {
    if GENERATION.load(Ordering::Relaxed) != id { return None; }
    // The webview owns this window throughout the main-thread callback.
    let window = unsafe { &*(w.ns_window().ok()? as *const NSWindow) };
    let point = objc2_app_kit::NSEvent::mouseLocation();
    let origin = window.frame().origin;
    let size = window.frame().size;
    let visible = window.isVisible();
    let over = inside(point.x - origin.x, point.y - origin.y, size.width, size.height, visible);
    let reveal = over && !visible;
    if reveal { window.orderFrontRegardless(); }
    if over != hovered || reveal {
        let _ = w.emit("notch_hover", (over, reveal));
    }
    Some(over)
}

#[test]
fn reveal_only_near_top_then_allow_moving_over_controls() {
    assert!(inside(117., 115., 234., 116., false));
    assert!(!inside(117., 30., 234., 116., false));
    assert!(inside(117., 30., 234., 116., true));
    assert!(!inside(235., 115., 234., 116., false));
    assert!(!inside(117., -1., 234., 116., true));
}
