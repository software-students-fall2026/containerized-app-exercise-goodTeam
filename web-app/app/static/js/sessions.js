const sessionList = document.getElementById("session-list");

async function loadSessions() {
  try {
    const response = await fetch("/api/sessions");
    if (!response.ok) {
      return;
    }
    const body = await response.json();
    showSessions(body.sessions);
  } catch (error) {
    console.error("Could not load past sessions", error);
  }
}

function showSessions(sessions) {
  sessionList.replaceChildren();
  if (sessions.length === 0) {
    const item = document.createElement("li");
    item.textContent = "No sessions yet.";
    sessionList.append(item);
    return;
  }
  sessions.forEach((session) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = describeSession(session);
    button.addEventListener("click", () => refreshDashboard(session.session_id));
    const item = document.createElement("li");
    item.append(button);
    sessionList.append(item);
  });
}

function describeSession(session) {
  const started = new Date(session.started).toLocaleString();
  return (
    started +
    " · " +
    session.count +
    " frames · avg focus " +
    session.avg_focus +
    " · " +
    session.focused_pct +
    "% fully focused"
  );
}

function disableSessionButtons() {
  sessionList.querySelectorAll("button").forEach((button) => {
    button.disabled = true;
  });
}

document.addEventListener("session-started", disableSessionButtons);
document.addEventListener("session-stopped", loadSessions);
loadSessions();