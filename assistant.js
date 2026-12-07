// Assistant page: chat, voice input/output and the study timer

var chatLog = document.getElementById("chat-log");
var chatForm = document.getElementById("chat-form");
var chatInput = document.getElementById("chat-input");
var micButton = document.getElementById("mic-button");
var voiceButton = document.getElementById("voice-button");
var voiceStatus = document.getElementById("voice-status");
var timerBox = document.getElementById("timer-box");
var timerLabel = document.getElementById("timer-label");
var timerLeft = document.getElementById("timer-left");
var timerFill = document.getElementById("timer-fill");
var timerStop = document.getElementById("timer-stop");
var quickButtons = document.querySelectorAll(".quick-btn");

var voiceOn = false;
var listening = false;
var timerEnd = 0;
var timerTotal = 0;
var timerHandle = null;
var timerName = "";

function pad(number) {
  if (number < 10) {
    return "0" + number;
  }
  return "" + number;
}

// the browser's own clock, so time and date are right for the user
function getClientTime() {
  var d = new Date();
  return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()) + " " +
    pad(d.getHours()) + ":" + pad(d.getMinutes()) + ":" + pad(d.getSeconds());
}

function scrollChat() {
  chatLog.scrollTop = chatLog.scrollHeight;
}

function addMessage(who, text, url, newTab) {
  var empty = chatLog.querySelector(".empty-note");
  if (empty) {
    empty.remove();
  }

  var row = document.createElement("div");
  row.className = "msg msg-" + who;
  var bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;

  if (url) {
    var link = document.createElement("a");
    link.href = url;
    link.textContent = "Open link";
    if (newTab) {
      link.target = "_blank";
      link.rel = "noopener";
    }
    bubble.appendChild(link);
  }

  row.appendChild(bubble);
  chatLog.appendChild(row);
  scrollChat();
}

function setStatus(text) {
  voiceStatus.textContent = text;
}

function speak(text) {
  if (!window.speechSynthesis) {
    return;
  }
  window.speechSynthesis.cancel();
  var speech = new SpeechSynthesisUtterance(text);
  window.speechSynthesis.speak(speech);
}

// ---------- study timer ----------

function formatTime(totalSeconds) {
  var hours = Math.floor(totalSeconds / 3600);
  var minutes = Math.floor((totalSeconds % 3600) / 60);
  var seconds = totalSeconds % 60;
  if (hours > 0) {
    return hours + ":" + pad(minutes) + ":" + pad(seconds);
  }
  return pad(minutes) + ":" + pad(seconds);
}

function stopTimer() {
  if (timerHandle) {
    clearInterval(timerHandle);
    timerHandle = null;
  }
  timerBox.hidden = true;
  timerFill.style.width = "0%";
}

function finishTimer() {
  var message = "Time is up! Your " + timerName + " timer has finished. Take a short break.";
  stopTimer();
  addMessage("bot", message, "", false);
  // the alert is spoken even when voice reply is off, so you do not miss it
  speak(message);
}

function tickTimer() {
  var left = Math.round((timerEnd - Date.now()) / 1000);
  if (left <= 0) {
    finishTimer();
    return;
  }
  timerLeft.textContent = formatTime(left);
  var donePercent = ((timerTotal - left) / timerTotal) * 100;
  timerFill.style.width = donePercent + "%";
}

function startTimer(seconds, label) {
  stopTimer();
  timerTotal = seconds;
  timerEnd = Date.now() + seconds * 1000;
  timerName = label;
  timerLabel.textContent = label;
  timerBox.hidden = false;
  tickTimer();
  timerHandle = setInterval(tickTimer, 500);
}

timerStop.addEventListener("click", function () {
  stopTimer();
  addMessage("bot", "Timer stopped.", "", false);
});

// ---------- reminders panel ----------

// reload the reminders panel after the assistant adds one
function refreshReminders() {
  fetch("/assistant")
    .then(function (response) {
      return response.text();
    })
    .then(function (html) {
      var page = new DOMParser().parseFromString(html, "text/html");
      var fresh = page.getElementById("reminder-box");
      var old = document.getElementById("reminder-box");
      if (fresh && old) {
        old.innerHTML = fresh.innerHTML;
      }
    });
}

// ---------- sending commands ----------

function handleReply(data) {
  addMessage("bot", data.reply, data.url, data.new_tab);

  if (voiceOn) {
    speak(data.reply);
  }
  if (data.timer_seconds > 0) {
    startTimer(data.timer_seconds, data.timer_label);
  }
  if (data.stop_timer) {
    stopTimer();
  }
  if (data.refresh_reminders) {
    refreshReminders();
  }
  if (data.url) {
    if (data.new_tab) {
      window.open(data.url, "_blank");
    } else {
      setTimeout(function () {
        window.location.href = data.url;
      }, 1200);
    }
  }
}

function sendMessage(text) {
  text = text.trim();
  if (text === "") {
    return;
  }
  addMessage("user", text, "", false);
  chatInput.value = "";

  fetch("/api/assistant", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: text, client_time: getClientTime() })
  })
    .then(function (response) {
      return response.json();
    })
    .then(function (data) {
      handleReply(data);
    })
    .catch(function () {
      addMessage("bot", "Could not reach the server. Check that the app is running.", "", false);
    });
}

chatForm.addEventListener("submit", function (event) {
  event.preventDefault();
  sendMessage(chatInput.value);
});

for (var i = 0; i < quickButtons.length; i++) {
  quickButtons[i].addEventListener("click", function (event) {
    sendMessage(event.currentTarget.dataset.command);
  });
}

// ---------- voice reply toggle ----------

voiceButton.addEventListener("click", function () {
  voiceOn = !voiceOn;
  if (voiceOn) {
    voiceButton.textContent = "Voice reply: On";
    if (!window.speechSynthesis) {
      setStatus("This browser cannot speak replies.");
    }
  } else {
    voiceButton.textContent = "Voice reply: Off";
    if (window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
  }
});

// ---------- voice input ----------

var SpeechRecognitionClass = window.SpeechRecognition || window.webkitSpeechRecognition;
var recognition = null;

function showListening(isListening) {
  listening = isListening;
  if (isListening) {
    micButton.classList.add("listening");
    micButton.textContent = "Listening";
    setStatus("Speak now.");
  } else {
    micButton.classList.remove("listening");
    micButton.textContent = "Mic";
  }
}

if (SpeechRecognitionClass) {
  recognition = new SpeechRecognitionClass();
  recognition.lang = "en-IN";
  recognition.interimResults = false;
  recognition.maxAlternatives = 1;

  recognition.onresult = function (event) {
    var heard = event.results[0][0].transcript;
    chatInput.value = heard;
    setStatus("");
    sendMessage(heard);
  };
  recognition.onerror = function (event) {
    setStatus("Mic problem: " + event.error + ". Check the microphone permission.");
  };
  recognition.onend = function () {
    showListening(false);
  };

  micButton.addEventListener("click", function () {
    if (listening) {
      recognition.stop();
      return;
    }
    try {
      recognition.start();
      showListening(true);
    } catch (error) {
      setStatus("Could not start the microphone.");
    }
  });
} else {
  micButton.disabled = true;
  setStatus("Voice input needs a browser like Chrome or Edge. You can still type.");
}

scrollChat();
