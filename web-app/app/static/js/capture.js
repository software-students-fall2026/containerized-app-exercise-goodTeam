const CAPTURE_INTERVAL_MS = 2000;
const JPEG_QUALITY = 0.8;

const video = document.getElementById("camera");
const canvas = document.getElementById("snapshot");
const startButton = document.getElementById("start-button");
const stopButton = document.getElementById("stop-button");
const captureStatus = document.getElementById("capture-status");
const latestScore = document.getElementById("latest-score");

let stream = null;
let captureTimer = null;
let sessionId = null;

async function startSession() {
  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: true });
  } catch (error) {
    captureStatus.textContent = "Could not access the camera: " + error.message;
    return;
  }

  video.srcObject = stream;
  sessionId = crypto.randomUUID();
  captureTimer = setInterval(captureFrame, CAPTURE_INTERVAL_MS);

  startButton.disabled = true;
  stopButton.disabled = false;
  captureStatus.textContent = "Session running: " + sessionId;
  latestScore.textContent = "-";

  document.dispatchEvent(
    new CustomEvent("session-started", { detail: { sessionId: sessionId } })
  );
}

function stopSession() {
  clearInterval(captureTimer);
  captureTimer = null;

  stream.getTracks().forEach((track) => track.stop());
  stream = null;
  video.srcObject = null;

  startButton.disabled = false;
  stopButton.disabled = true;
  captureStatus.textContent = "Session finished: " + sessionId;

  document.dispatchEvent(
    new CustomEvent("session-stopped", { detail: { sessionId: sessionId } })
  );
}

function captureFrame() {
  if (video.videoWidth === 0) {
    return;
  }

  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
  canvas.toBlob(sendFrame, "image/jpeg", JPEG_QUALITY);
}

async function sendFrame(blob) {
  const form = new FormData();
  form.append("session_id", sessionId);
  form.append("image", blob, "frame.jpg");

  try {
    const response = await fetch("/frame", { method: "POST", body: form });
    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }
    const result = await response.json();
    if (response.ok) {
      latestScore.textContent = describeResult(result);
    } else {
      latestScore.textContent = "Error: " + result.error;
    }
  } catch (error) {
    latestScore.textContent = "Error: could not reach the server";
  }
}

function describeResult(result) {
  if (!result.face_detected) {
    return result.focus_score + " (no face detected)";
  }
  const eyes = ["no eyes", "one eye", "both eyes"][Math.min(result.eye_count, 2)];
  const position = result.well_positioned ? "" : ", too far or off-centre";
  return result.focus_score + " (face, " + eyes + position + ")";
}

startButton.addEventListener("click", startSession);
stopButton.addEventListener("click", stopSession);
