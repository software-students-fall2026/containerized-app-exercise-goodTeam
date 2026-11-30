const sessionList = document.getElementById("session-list");

async function loadSessions() {
  try {
    const response = await fetch("/api/sessions");
    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }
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
    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "delete-button";
    deleteButton.textContent = "Delete";
    deleteButton.addEventListener("click", () => deleteSession(session));
    const item = document.createElement("li");
    item.append(button, deleteButton);
    sessionList.append(item);
  });
}

async function deleteSession(session) {
  const started = new Date(session.started).toLocaleString();
  if (!confirm("Delete the session from " + started + "?")) {
    return;
  }
  try {
    const response = await fetch(
      "/api/sessions/" + encodeURIComponent(session.session_id),
      { method: "DELETE" }
    );
    // 404 means it was already gone, so the list just needs refreshing.
    if (!response.ok && response.status !== 404) {
      throw new Error("status " + response.status);
    }
    if (shownSessionId === session.session_id) {
      clearDashboard();
    }
  } catch (error) {
    alert("Could not delete the session.");
    console.error("Could not delete session", error);
  }
  loadSessions();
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