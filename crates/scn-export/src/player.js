"use strict";

const deck = JSON.parse(document.getElementById("scenima-deck").textContent);
document.title = deck.title;
const steps = deck.slides.flatMap(slide => slide.steps);
const videos = document.querySelectorAll("video");
let index = 0;
let phase;

function play() {
    const video = videos[index];
    phase = "playing";
    video.play().catch(error => {
        // A quick navigation can interrupt play before it starts.
        if (error.name !== "AbortError" && video === videos[index] && phase === "playing") {
            phase = "first";
            console.warn(error);
        }
    });
}

function hold() {
    phase = "held";
    const video = videos[index];
    video.pause();
    // Seek inside the last sample of a 30 fps clip, including one-frame clips.
    const seek = () => { video.currentTime = Math.max(0, video.duration - 1 / 60); };
    if (video.readyState >= HTMLMediaElement.HAVE_METADATA) seek();
    else video.onloadedmetadata = seek;
}

function enter(target, back = false) {
    const old = videos[index];
    old.pause();
    old.onloadedmetadata = null;
    old.hidden = true;

    index = target;
    const video = videos[index];
    video.hidden = false;
    video.preload = "auto";
    if (back) return hold();
    if (video.readyState) video.currentTime = 0;
    phase = "first";
    if (steps[index].autoplay || !steps[index].animated) play();
}

for (const video of videos) {
    video.onended = () => {
        if (video === videos[index] && video.ended) phase = "held";
    };
}

function next() {
    if (phase === "first") play();
    else if (phase === "playing") hold();
    else if (index + 1 < steps.length) enter(index + 1);
}

function fullscreen() {
    const root = document.documentElement;
    if (document.fullscreenElement || document.webkitFullscreenElement) {
        (document.exitFullscreen || document.webkitExitFullscreen).call(document);
    } else {
        (root.requestFullscreen || root.webkitRequestFullscreen).call(root);
    }
}

document.addEventListener("keydown", event => {
    if (event.ctrlKey || event.metaKey || event.altKey || event.repeat) return;
    switch (event.key) {
        case " ":
        case "ArrowRight":
            next();
            break;
        case "ArrowLeft":
            if (index > 0) enter(index - 1, true);
            break;
        case "f":
        case "F":
            fullscreen();
            break;
        default:
            return;
    }
    event.preventDefault();
});

enter(0);
