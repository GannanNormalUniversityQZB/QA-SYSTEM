const state = {
  sessionId: null,
  sessions: [],
  loading: false,
  selectedModel: "qwen3:8b",
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

// ---------- Init ----------
document.addEventListener("DOMContentLoaded", async () => {
  await loadSessions();
  if (!state.sessionId) {
    await createSession();
  }
  checkHealth();
  bindEvents();
});

// ---------- API helpers ----------
async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  return res.json();
}

// ---------- Session ----------
async function loadSessions() {
  const result = await api("/api/sessions");
  if (result.code === 0) {
    state.sessions = result.data.sessions;
    renderSessionList();
    if (state.sessions.length > 0 && !state.sessionId) {
      switchSession(state.sessions[0].session_id);
    }
  }
}

async function createSession() {
  const result = await api("/api/sessions", { method: "POST" });
  if (result.code === 0) {
    var s = result.data;
    // insert after last pinned session
    var insertIdx = state.sessions.length;
    for (var i = 0; i < state.sessions.length; i++) {
      if (!state.sessions[i].pinned) { insertIdx = i; break; }
    }
    state.sessions.splice(insertIdx, 0, s);
    renderSessionList();
    switchSession(s.session_id);
  }
}

async function switchSession(sid) {
  state.sessionId = sid;
  const result = await api(`/api/sessions/${sid}`);
  if (result.code === 0) {
    renderMessages(result.data.messages || []);
  }
  $("#currentSessionTitle").textContent =
    state.sessions.find((s) => s.session_id === sid)?.title || "QA 问答系统";
  highlightActiveSession();
}

async function deleteSession(sid) {
  var s = state.sessions.find(function(x) { return x.session_id === sid; });
  var label = s ? s.title : sid.slice(0, 8);
  showConfirm("确定删除会话「" + escapeHtml(label) + "」？删除后不可恢复。", async function() {
    var result = await api("/api/sessions/" + sid, { method: "DELETE" });
    if (result.code === 0) {
      state.sessions = state.sessions.filter(function(x) { return x.session_id !== sid; });
      renderSessionList();
      if (sid === state.sessionId && state.sessions.length > 0) {
        switchSession(state.sessions[0].session_id);
      } else if (state.sessions.length === 0) {
        await createSession();
      }
    }
  });
}

function sortSessions() {
  state.sessions.sort(function(a, b) {
    if (a.pinned !== b.pinned) return a.pinned ? -1 : 1;
    return b.updated_at.localeCompare(a.updated_at);
  });
}

async function togglePin(sid) {
  var s = state.sessions.find(function(x) { return x.session_id === sid; });
  if (!s) return;
  var newPinned = !s.pinned;
  var result = await api("/api/sessions/" + sid + "/pin", {
    method: "PUT",
    body: JSON.stringify({ pinned: newPinned }),
  });
  if (result.code === 0) {
    s.pinned = newPinned;
    s.pinned_at = newPinned ? new Date().toISOString() : "";
    sortSessions();
    renderSessionList();
  }
}

function startRename(sid) {
  var s = state.sessions.find(function(x) { return x.session_id === sid; });
  if (!s) return;
  // find the title element and replace with input
  var item = document.querySelector('.session-item[data-sid="' + sid + '"]');
  if (!item) return;
  var titleEl = item.querySelector(".session-item-title");
  if (!titleEl) return;
  var oldTitle = s.title || "";
  var input = document.createElement("input");
  input.className = "session-item-rename-input";
  input.value = oldTitle;
  input.setAttribute("maxlength", "40");
  titleEl.replaceWith(input);
  input.focus();
  input.select();

  var done = async function(save) {
    var newTitle = save ? input.value.trim() : oldTitle;
    var replaceWith = document.createElement("div");
    replaceWith.className = "session-item-title";
    if (save && newTitle && newTitle !== oldTitle) {
      var result = await api("/api/sessions/" + sid + "/rename", {
        method: "PUT",
        body: JSON.stringify({ title: newTitle }),
      });
      if (result.code === 0) {
        s.title = newTitle;
        $("#currentSessionTitle").textContent = newTitle;
        renderSessionList();
        return;
      }
    }
    replaceWith.textContent = newTitle || "新会话";
    input.replaceWith(replaceWith);
  };

  input.addEventListener("keydown", function(e) {
    if (e.key === "Enter") { e.preventDefault(); done(true); }
    if (e.key === "Escape") { e.preventDefault(); done(false); }
  });
  input.addEventListener("blur", function() { done(true); });
}

function renderSessionList() {
  var el = $("#sessionList");
  el.innerHTML = state.sessions
    .map(function(s) {
      var pinnedIcon = s.pinned ? ' <span class="pin-icon" title="已置顶">&#128204;</span>' : "";
      return '<div class="session-item' + (s.session_id === state.sessionId ? " active" : "") + '" data-sid="' + s.session_id + '">' +
        '<div class="session-item-title">' + escapeHtml(s.title || "新会话") + pinnedIcon + '</div>' +
        '<div class="session-item-meta">' + s.message_count + ' 条消息</div>' +
        '<button class="session-item-menu-btn" data-menu="' + s.session_id + '" title="更多操作">&#8942;</button>' +
        '<div class="session-menu" data-menu-dropdown="' + s.session_id + '">' +
          '<button class="session-menu-item pin-action">' + (s.pinned ? "&#128205; 取消置顶" : "&#128204; 置顶") + '</button>' +
          '<button class="session-menu-item rename-action">&#9998; 重命名</button>' +
          '<button class="session-menu-item delete-action">&#10005; 删除</button>' +
        '</div>' +
      '</div>';
    })
    .join("");
}

// Toggle dropdown menu
function toggleMenu(sid, show) {
  var dropdown = document.querySelector('[data-menu-dropdown="' + sid + '"]');
  if (!dropdown) return;
  // close all other menus
  document.querySelectorAll(".session-menu.open").forEach(function(d) {
    if (d !== dropdown) d.classList.remove("open");
  });
  if (typeof show === "boolean") {
    dropdown.classList.toggle("open", show);
  } else {
    dropdown.classList.toggle("open");
  }
}

function highlightActiveSession() {
  $$(".session-item").forEach(function(el) {
    el.classList.toggle("active", el.dataset.sid === state.sessionId);
  });
}

// ---------- Messages ----------
function renderMessages(messages) {
  const el = $("#chatMessages");
  if (messages.length === 0) {
    el.innerHTML = `
      <div class="welcome-hint">
        <p>欢迎使用 QA 问答系统</p>
        <small>在下方输入问题开始对话</small>
      </div>`;
    return;
  }
  el.innerHTML = messages
    .map(
      (m) => `
    <div class="message ${m.role}">
      <div class="message-avatar">${m.role === "user" ? "U" : "A"}</div>
      <div class="message-bubble">
        ${m.role === "assistant" && m.thinking ? renderThinking(m.thinking) : ""}
        <div class="message-content">${m.role === "assistant" ? renderMarkdown(m.content) : escapeHtml(m.content)}</div>
        ${m.sources && m.sources.length > 0 ? renderSources(m.sources) : ""}
      </div>
    </div>`
    )
    .join("");
  el.scrollTop = el.scrollHeight;
}

function renderMarkdown(text) {
  try {
    if (typeof marked !== "undefined") {
      marked.setOptions({ breaks: true, gfm: true });
      return marked.parse(text);
    }
  } catch (_) {}
  return escapeHtml(text).replace(/\n/g, "<br>");
}

function renderThinking(thinking, streaming) {
  if (!thinking) return "";
  var cls = streaming ? " thinking-block streaming" : " thinking-block";
  var open = streaming ? " open" : "";
  var expanded = streaming ? " expanded" : "";
  var label = streaming ? "思考中..." : "思考过程";
  return '<div class="' + cls + '">' +
    '<button class="thinking-toggle' + expanded + '" onclick="this.nextElementSibling.classList.toggle(\'open\'); this.classList.toggle(\'expanded\');">' +
      '<span class="thinking-icon">&#9679;</span>' +
      label +
      '<span class="thinking-arrow">&#9660;</span>' +
    '</button>' +
    '<div class="thinking-content' + open + '">' +
      escapeHtml(thinking).replace(/\n/g, "<br>") +
    '</div>' +
    '</div>';
}

function renderSources(sources) {
  const id = "sources-" + Math.random().toString(36).slice(2, 8);
  return `
    <div class="sources-block">
      <button class="sources-toggle" onclick="this.nextElementSibling.classList.toggle('open')">
        查看引用来源 (${sources.length})
      </button>
      <div class="sources-list">
        ${sources
          .map(
            (s) =>
              `<div class="source-item">
                <span class="source-doc">${escapeHtml(s.document)}</span>
                <div>${escapeHtml(s.snippet)}</div>
              </div>`
          )
          .join("")}
      </div>
    </div>`;
}

function appendMessage(role, content, sources, thinking) {
  const el = $("#chatMessages");
  const hint = el.querySelector(".welcome-hint");
  if (hint) hint.remove();
  const loading = el.querySelector(".message-loading");
  if (loading) loading.remove();

  const div = document.createElement("div");
  div.className = `message ${role}`;
  div.innerHTML = `
    <div class="message-avatar">${role === "user" ? "U" : "A"}</div>
    <div class="message-bubble">
      ${role === "assistant" && thinking ? renderThinking(thinking) : ""}
      <div class="message-content">${role === "assistant" ? renderMarkdown(content) : escapeHtml(content)}</div>
      ${sources && sources.length > 0 ? renderSources(sources) : ""}
    </div>`;
  el.appendChild(div);
  el.scrollTop = el.scrollHeight;
}

function showLoading() {
  const el = $("#chatMessages");
  const hint = el.querySelector(".welcome-hint");
  if (hint) hint.remove();
  const div = document.createElement("div");
  div.className = "message-loading";
  div.innerHTML =
    '<span>思考中</span><span class="dot-pulse"><span></span><span></span><span></span></span>';
  el.appendChild(div);
  el.scrollTop = el.scrollHeight;
}

function hideLoading() {
  const el = $("#chatMessages");
  const loading = el.querySelector(".message-loading");
  if (loading) loading.remove();
}

// ---------- Ask ----------
async function askQuestion() {
  if (state.loading) return;
  var input = $("#questionInput");
  var question = input.value.trim();
  if (!question) return;

  state.loading = true;
  $("#btnSend").disabled = true;
  appendMessage("user", question);
  input.value = "";
  input.style.height = "auto";

  var model = state.selectedModel;

  // Create streaming assistant message container
  var msgDiv = createStreamingMessage();
  var thinkingEl = msgDiv.querySelector(".thinking-content");
  var answerEl = msgDiv.querySelector(".message-content");
  var thinkingBlock = msgDiv.querySelector(".thinking-block");
  var thinkingToggle = msgDiv.querySelector(".thinking-toggle");
  var thinkingLabel = msgDiv.querySelector(".thinking-label");
  var sourcesBlock = msgDiv.querySelector(".sources-block");
  var hasThinking = false;

  try {
    var response = await fetch("/api/ask/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: question,
        model: model,
        session_id: state.sessionId,
      }),
    });

    if (!response.ok) {
      throw new Error("HTTP " + response.status);
    }

    var reader = response.body.getReader();
    var decoder = new TextDecoder();
    var buffer = "";

    while (true) {
      var _e = await reader.read();
      var done = _e.done, value = _e.value;
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      var lines = buffer.split("\n");
      buffer = lines.pop() || "";

      var eventType = "";
      for (var i = 0; i < lines.length; i++) {
        var line = lines[i];
        if (line.startsWith("event: ")) {
          eventType = line.slice(7);
        } else if (line.startsWith("data: ")) {
          var data = line.slice(6).replace(/\\n/g, "\n");
          handleSSE(eventType, data);
          eventType = "";
        }
      }
    }

    reader.releaseLock();
  } catch (err) {
    if (thinkingBlock && !hasThinking) {
      thinkingBlock.style.display = "none";
    }
    if (answerEl) {
      answerEl.innerHTML = renderMarkdown("[错误] 网络请求失败: " + escapeHtml(err.message));
    }
  }

  state.loading = false;
  $("#btnSend").disabled = false;

  function handleSSE(type, data) {
    switch (type) {
      case "thinking":
        hasThinking = true;
        thinkingBlock.style.display = "";
        thinkingContent += data;
        thinkingEl.appendChild(document.createTextNode(data));
        break;
      case "answer":
        answerContent += data;
        answerEl.innerHTML = renderMarkdown(answerContent);
        break;
      case "done":
        try {
          var doneData = JSON.parse(data);
          // finalize thinking block
          if (hasThinking && thinkingBlock) {
            thinkingToggle.classList.remove("expanded");
            thinkingEl.innerHTML = escapeHtml(doneData.thinking || "").replace(/\n/g, "<br>");
            thinkingEl.classList.remove("open");
            thinkingBlock.classList.remove("streaming");
            if (thinkingLabel) thinkingLabel.textContent = "思考过程";
          } else if (!hasThinking && thinkingBlock) {
            thinkingBlock.style.display = "none";
          }
          // update answer with final content
          answerContent = doneData.answer || answerContent;
          answerEl.innerHTML = renderMarkdown(answerContent);
          // add sources
          if (doneData.sources && doneData.sources.length > 0 && sourcesBlock) {
            sourcesBlock.innerHTML = renderSourcesContent(doneData.sources);
            sourcesBlock.style.display = "";
          }
          // update session
          if (doneData.session_id && doneData.session_id !== state.sessionId) {
            state.sessionId = doneData.session_id;
          }
          loadSessions().then(function() {
            // update top bar title from latest session list
            var cur = state.sessions.find(function(x) { return x.session_id === state.sessionId; });
            if (cur && cur.title) {
              $("#currentSessionTitle").textContent = cur.title;
            }
          });
        } catch (_e) {}
        break;
      case "error":
        if (answerEl) {
          answerEl.innerHTML = renderMarkdown("[错误] " + escapeHtml(data));
        }
        break;
    }
    // auto-scroll
    var chatEl = $("#chatMessages");
    chatEl.scrollTop = chatEl.scrollHeight;
  }
}

// Streaming message state
var thinkingContent = "";
var answerContent = "";

function createStreamingMessage() {
  thinkingContent = "";
  answerContent = "";
  var el = $("#chatMessages");
  var hint = el.querySelector(".welcome-hint");
  if (hint) hint.remove();
  var loading = el.querySelector(".message-loading");
  if (loading) loading.remove();

  var div = document.createElement("div");
  div.className = "message assistant";
  div.innerHTML =
    '<div class="message-avatar">A</div>' +
    '<div class="message-bubble">' +
      '<div class="thinking-block streaming" style="display:none">' +
        '<button class="thinking-toggle expanded" onclick="var c=this.nextElementSibling;c.classList.toggle(\'open\');this.classList.toggle(\'expanded\');">' +
          '<span class="thinking-icon">&#9679;</span>' +
          '<span class="thinking-label">思考中...</span>' +
          '<span class="thinking-arrow">&#9660;</span>' +
        '</button>' +
        '<div class="thinking-content open"></div>' +
      '</div>' +
      '<div class="message-content"></div>' +
      '<div class="sources-block" style="display:none"></div>' +
    '</div>';
  el.appendChild(div);
  el.scrollTop = el.scrollHeight;
  return div;
}

function renderSourcesContent(sources) {
  return '' +
    '<button class="sources-toggle" onclick="this.nextElementSibling.classList.toggle(\'open\')">' +
      '查看引用来源 (' + sources.length + ')' +
    '</button>' +
    '<div class="sources-list">' +
      sources.map(function(s) {
        return '<div class="source-item">' +
          '<span class="source-doc">' + escapeHtml(s.document) + '</span>' +
          '<div>' + escapeHtml(s.snippet) + '</div>' +
        '</div>';
      }).join("") +
    '</div>';
}

// ---------- Health ----------
async function checkHealth() {
  try {
    const result = await api("/api/health");
    const dot = $("#statusDot");
    if (result.code === 0 && result.data.ollama === "connected") {
      dot.className = "status-dot ok";
      dot.title = "Ollama 已连接";
    } else {
      dot.className = "status-dot error";
      dot.title = "Ollama 未连接";
    }
  } catch (_) {
    const dot = $("#statusDot");
    dot.className = "status-dot error";
    dot.title = "服务异常";
  }
}

// ---------- UI helpers ----------
function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

function showConfirm(message, onConfirm) {
  const overlay = document.createElement("div");
  overlay.className = "confirm-overlay";
  overlay.innerHTML = `
    <div class="confirm-box">
      <p>${escapeHtml(message)}</p>
      <div class="confirm-buttons">
        <button class="confirm-btn-cancel">取消</button>
        <button class="confirm-btn-danger">确认删除</button>
      </div>
    </div>`;
  overlay.querySelector(".confirm-btn-cancel").onclick = () => overlay.remove();
  overlay.querySelector(".confirm-btn-danger").onclick = () => {
    overlay.remove();
    onConfirm();
  };
  overlay.addEventListener("click", (e) => {
    if (e.target === overlay) overlay.remove();
  });
  document.body.appendChild(overlay);
}

// ---------- Events ----------
function bindEvents() {
  $("#btnSend").addEventListener("click", askQuestion);

  $("#questionInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && e.shiftKey) {
      e.preventDefault();
      askQuestion();
    }
  });

  $("#btnNewSession").addEventListener("click", createSession);
  $("#btnToggleSidebar").addEventListener("click", () => {
    $("#sidebar").classList.toggle("collapsed");
  });

  $("#sessionList").addEventListener("click", function(e) {
    var item = e.target.closest(".session-item");
    if (!item) return;
    var sid = item.dataset.sid;
    var menuBtn = e.target.closest(".session-item-menu-btn");
    var menuItem = e.target.closest(".session-menu-item");
    if (menuBtn) {
      e.stopPropagation();
      toggleMenu(menuBtn.dataset.menu);
      return;
    }
    if (menuItem) {
      e.stopPropagation();
      toggleMenu(sid, false);
      if (menuItem.classList.contains("pin-action")) {
        togglePin(sid);
      } else if (menuItem.classList.contains("rename-action")) {
        startRename(sid);
      } else if (menuItem.classList.contains("delete-action")) {
        deleteSession(sid);
      }
      return;
    }
    switchSession(sid);
  });

  // Close menus when clicking outside
  document.addEventListener("click", function(e) {
    if (!e.target.closest(".session-item-menu-btn") && !e.target.closest(".session-menu")) {
      document.querySelectorAll(".session-menu.open").forEach(function(d) {
        d.classList.remove("open");
      });
    }
  });

  // Custom model dropdown
  var selectWrap = $("#modelSelectWrap");
  var selectBtn = $("#modelSelectBtn");
  var selectOpts = $("#modelSelectOptions");
  selectBtn.addEventListener("click", function(e) {
    e.stopPropagation();
    selectWrap.classList.toggle("open");
  });
  selectOpts.addEventListener("click", function(e) {
    var opt = e.target.closest(".custom-option");
    if (!opt) return;
    var val = opt.dataset.value;
    var txt = opt.textContent;
    state.selectedModel = val;
    $("#modelSelectText").textContent = txt;
    selectOpts.querySelectorAll(".custom-option").forEach(function(o) {
      if (o.dataset.value === val) { o.classList.add("selected"); } else { o.classList.remove("selected"); }
    });
    selectWrap.classList.remove("open");
  });
  document.addEventListener("click", function(e) {
    if (!selectWrap.contains(e.target)) {
      selectWrap.classList.remove("open");
    }
  });

  // Auto resize textarea
  $("#questionInput").addEventListener("input", function () {
    this.style.height = "auto";
    this.style.height = Math.max(72, Math.min(this.scrollHeight, 160)) + "px";
  });
}
