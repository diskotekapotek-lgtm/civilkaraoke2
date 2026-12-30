// Inside the two tabs each player sits in a frame of its own, and a frame keeps the keyboard and the
// mouse to itself. That is why the bar along the top stopped answering k, c, v and h as soon as you
// clicked into a player: the bar never saw the key at all. This passes the few things the bar needs
// upwards, and nothing else.
//
// Loaded by the pages that sit in a frame. Opened on its own a page has nothing above it, so this
// does nothing at all.
(function () {
  "use strict";

  // ---------- the way back ----------
  // Everything here could be left by pressing Escape and nothing else, which is no use with a mouse
  // in your hand. So every page gets an arrow in its top left corner that goes back one step.
  //
  // What one step means is the page's own business, so each page says: it sets window.goBack to
  // whatever it should do, and window.goBackShown to false while there is nowhere to go (the song
  // list is already the first screen, so the arrow stays out of the way there). A page that says
  // nothing gets the sensible default - leave this tab for the songs, or the browser's own Back.
  // Barely there until it is wanted: no outline, no disc behind it, just the mark itself, faint.
  // Pointing at it brings it up. It has to be unobtrusive because it sits over the words on a
  // screen somebody is singing from.
  var CSS = "#back{position:fixed;top:10px;left:10px;z-index:70;width:30px;height:30px;" +
            "display:grid;place-items:center;padding:0;border:0;background:none;" +
            "color:#cfe8fb;font:17px/1 system-ui,sans-serif;" +
            "text-shadow:0 0 4px rgb(0 0 0/.9);" +
            "cursor:pointer;opacity:.16;transition:opacity .2s}" +
            "#back:hover,#back:focus-visible{opacity:.85}" +
            "#back[hidden]{display:none}" +
            "body.projector #back{display:none}";

  function addBack() {
    if (document.getElementById("back")) return;
    var style = document.createElement("style");
    style.textContent = CSS;
    document.head.appendChild(style);
    var b = document.createElement("button");
    b.id = "back";
    b.type = "button";
    b.title = "Back";
    b.setAttribute("aria-label", "Back");
    b.textContent = "\u2190";
    b.onclick = function () {
      if (typeof window.goBack === "function") return window.goBack();
      if (parent !== window) return parent.postMessage({type: "shell-key", key: "k"}, "*");
      if (history.length > 1) history.back();
    };
    document.body.appendChild(b);
    // the page may only know later whether there is anywhere to go, so it is asked now and then
    setInterval(function () {
      b.hidden = typeof window.goBackShown === "function" && window.goBackShown() === false;
    }, 300);
  }
  if (document.readyState === "loading") addEventListener("DOMContentLoaded", addBack);
  else addBack();

  // ---------- passing the bar's keys and the mouse upwards ----------
  if (parent === window) return;

  // The two keys that move between the pages the window holds: k the karaoke player, v the Pi's
  // picture. A frame keeps the keyboard to itself, so they are passed up rather than lost. The
  // players themselves use no letter keys, so nothing is taken from them. There used to be c for
  // a Chimera tab and h for hiding the bar; both are gone, along with the bar.
  var BAR_KEYS = {k: 1, v: 1};
  addEventListener("keydown", function (e) {
    if (e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
    var tag = (e.target && e.target.tagName) || "";
    if (/INPUT|TEXTAREA|SELECT/.test(tag)) return;      // someone is typing, so leave them to it
    var k = (e.key || "").toLowerCase();
    if (BAR_KEYS[k]) parent.postMessage({type: "shell-key", key: k}, "*");
  });

  // "the mouse is still being moved down here", so the bar knows not to go away. A few times a
  // second says that just as well as every pixel does, and costs the page nothing.
  var last = 0;
  addEventListener("mousemove", function () {
    var now = Date.now();
    if (now - last < 200) return;
    last = now;
    parent.postMessage({type: "shell-wake"}, "*");
  });
})();
