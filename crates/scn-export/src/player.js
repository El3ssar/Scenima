"use strict";

const deck = JSON.parse(document.getElementById("scenima-deck").textContent);
document.title = deck.title;
const steps = deck.slides.flatMap(slide => slide.steps.map((step, i) => ({
    ...step,
    backToOpening: i === 0 && slide.back_to_opening,
})));
const videos = document.querySelectorAll("video");
const still = document.querySelector("canvas").getContext("2d");
let index = 0;
let phase;
let visible;
let pending;

function play() {
    const video = videos[index];
    phase = "playing";
    if (pending) return; // Start after the first frame is on screen.
    video.play().catch(error => {
        // A quick navigation can interrupt play before it starts.
        if (error.name !== "AbortError" && video === videos[index] && phase === "playing") {
            phase = "first";
            console.warn(error);
        }
    });
}

function prepare(last) {
    pending?.abort();
    const request = new AbortController();
    pending = request;
    const { signal } = request;
    const video = videos[index];
    video.pause();

    function position() {
        // Aim halfway through the last sample of a 30 fps clip.
        const time = last ? Math.max(0, video.duration - 1 / 60) : 0;
        const seek = video.currentTime !== time && !(last && video.ended);
        function ready() {
            return !video.seeking && video.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA;
        }

        function show() {
            if (signal.aborted || !ready()) return;
            request.abort();
            pending = null;
            visible?.classList.remove("current");
            visible = video;
            video.classList.add("current");
            if (phase === "playing") play();
        }

        // A paused, preloaded video may have already delivered its only frame.
        if (!seek && ready()) return show();

        // When skipping ahead within the visible clip, preserve its picture
        // independently of the decoder while it seeks.
        if (visible === video) {
            still.drawImage(video, 0, 0);
            video.classList.remove("current");
            visible = null;
        }

        if (video.requestVideoFrameCallback) {
            let callback;
            function frame(_, { mediaTime }) {
                if (signal.aborted) return;
                // A frame queued before the seek can arrive after it.
                if (Math.abs(mediaTime - time) <= 1 / 60 + 0.001 && ready()) show();
                else callback = video.requestVideoFrameCallback(frame);
            }
            callback = video.requestVideoFrameCallback(frame);
            signal.addEventListener("abort", () => video.cancelVideoFrameCallback(callback));
        }

        // Paused seeks within the same sample can finish without a new
        // compositor callback. Give the compositor a paint before revealing.
        function decoded() {
            if (!ready()) return;
            if (video.requestVideoFrameCallback) {
                requestAnimationFrame(() => requestAnimationFrame(show));
            } else {
                show();
            }
        }
        video.addEventListener("seeked", decoded, { signal });
        video.addEventListener("loadeddata", decoded, { signal });
        if (seek) video.currentTime = time;
    }

    if (video.readyState >= HTMLMediaElement.HAVE_METADATA) position();
    else video.addEventListener("loadedmetadata", position, { once: true, signal });
}

function hold() {
    phase = "held";
    prepare(true);
}

function enter(target, back = false) {
    videos[index].pause();
    index = target;
    if (back) return hold();
    phase = steps[index].autoplay || !steps[index].animated ? "playing" : "first";
    prepare(false);
}

for (const video of videos) {
    video.onended = () => {
        if (!pending && video === videos[index] && video.ended) phase = "held";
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
            if (phase !== "first" && steps[index].backToOpening) {
                phase = "first";
                prepare(false);
            } else if (index > 0) {
                enter(index - 1, true);
            }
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
