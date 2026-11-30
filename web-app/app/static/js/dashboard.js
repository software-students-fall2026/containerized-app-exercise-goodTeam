const REFRESH_INTERVAL_MS = 3000;

const frameCount = document.getElementById("frame-count");
const averageFocus = document.getElementById("average-focus");
const focusedPercent = document.getElementById("focused-percent");

const focusChart = new Chart(document.getElementById("focus-chart"), {
  type: "line",
  data: {
    labels: [],
    datasets: [
      {
        label: "Focus score",
        data: [],
        borderColor: "#2563eb",
        tension: 0.2,
      },
    ],
  },
  options: {
    animation: false,
    scales: {
      y: { min: 0, max: 100 },
    },
  },
});

let refreshTimer = null;
let shownSessionId = null;

async function refreshDashboard(sessionId) {
  shownSessionId = sessionId;
  try {
    const response = await fetch("/api/sessions/" + encodeURIComponent(sessionId));
    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }
    if (!response.ok) {
      return;
    }
    const session = await response.json();
    showSummary(session.summary);
    showFrames(session.frames);
  } catch (error) {
    console.error("Could not load session data", error);
  }
}

function showSummary(summary) {
  frameCount.textContent = summary.count;
  averageFocus.textContent = summary.avg_focus;
  focusedPercent.textContent = summary.focused_pct + "%";
}

function showFrames(frames) {
  focusChart.data.labels = frames.map((frame) =>
    new Date(frame.ts).toLocaleTimeString()
  );
  focusChart.data.datasets[0].data = frames.map((frame) => frame.focus_score);
  focusChart.update();
}

function clearDashboard() {
  shownSessionId = null;
  showSummary({ count: 0, avg_focus: 0, focused_pct: 0 });
  showFrames([]);
}

function startRefreshing(event) {
  const sessionId = event.detail.sessionId;
  showSummary({ count: 0, avg_focus: 0, focused_pct: 0 });
  showFrames([]);
  refreshTimer = setInterval(() => refreshDashboard(sessionId), REFRESH_INTERVAL_MS);
}

function stopRefreshing(event) {
  clearInterval(refreshTimer);
  refreshTimer = null;
  refreshDashboard(event.detail.sessionId);
}

document.addEventListener("session-started", startRefreshing);
document.addEventListener("session-stopped", stopRefreshing);
