// The motion of the "How it works" figure. It only moves what the build script drew:
// an agent's report travels to the Flipper, and an answer travels back.
export function startFigure(root, data) {
  const stage = root.querySelector('.fab-stage');
  const svg = stage.querySelector('svg');
  const all = (selector) => [...svg.querySelectorAll(selector)];
  const panes = all('[data-pane]');
  const tools = panes.map((pane) => pane.querySelector('[data-part="tool"]'));
  const cells = all('[data-cell]');
  const rows = all('[data-view="list"] [data-row]');
  const radio = svg.querySelector('[data-part="radio"]');
  const led = svg.querySelector('[data-part="led"]');
  const link = svg.querySelector('[data-part="link"]');
  const pulse = svg.querySelector('[data-part="pulse"]');
  const okButton = svg.querySelector('[data-part="ok"]');
  const hit = svg.querySelector('[data-part="flipper-hit"]');
  const readout = root.querySelector('[data-readout]');
  const still = window.matchMedia('(prefers-reduced-motion: reduce)');
  const length = link.getTotalLength();
  const agents = data.agents;

  let clock = 0; // seconds of figure time
  let queue = []; // what happens next: {at, run}
  let travel = null; // the dot on the link: {from, to, start, time}
  let press = 0; // how far the OK button is down, 0 to 1
  let pressTo = 0;
  let waiting = false; // a question is open on the Flipper
  let touring = !still.matches;
  let step = 0;
  let visible = false;
  let frame = 0;
  let last = 0;
  let idle = 0;

  const say = (text) => {
    if (readout && readout.textContent !== text) readout.textContent = text;
  };
  const toggle = (list, index, on) => list.forEach((item, i) => item.classList.toggle('is-on', on && i === index));
  const later = (seconds, run) => queue.push({ at: clock + (still.matches ? 0 : seconds), run });
  const send = (from, to, time) => {
    travel = { from, to, start: clock, time: still.matches ? 0 : time };
  };
  const ease = (t) => t * t * (3 - 2 * t);

  function quiet() {
    queue = [];
    travel = null;
    waiting = false;
    pressTo = 0;
    panes.forEach((pane) => pane.classList.remove('is-on'));
    cells.forEach((cell) => cell.classList.remove('is-on'));
    radio.classList.remove('is-on');
    led.classList.remove('is-on');
    stage.setAttribute('data-view', 'list');
    agents.forEach((agent, i) => {
      tools[i].textContent = '> ' + agent.tool;
    });
  }

  // One agent reports a tool call: its pane, its cell in the daemon, the link, its row on the Flipper.
  function report(index) {
    const agent = agents[index];
    quiet();
    toggle(panes, index, true);
    say(agent.label + ' runs ' + agent.tool);
    later(0.35, () => {
      toggle(cells, index, true);
      radio.classList.add('is-on');
      send(0, 1, 0.85);
      say(agent.label + ' reports through ' + agent.via);
    });
    later(1.25, () => {
      toggle(rows, index, true);
      led.classList.add('is-on');
      say('Row ' + (index + 1) + ' on the Flipper: ' + agent.label);
    });
    later(1.75, () => led.classList.remove('is-on'));
    later(2.7, () => {
      radio.classList.remove('is-on');
      next();
    });
  }

  // Claude Code asks permission: the question opens on the Flipper and waits for OK.
  function ask() {
    quiet();
    toggle(panes, 0, true);
    tools[0].textContent = 'Allow Bash?';
    say('Claude Code asks: Allow Bash?');
    later(0.35, () => {
      toggle(cells, 0, true);
      radio.classList.add('is-on');
      send(0, 1, 0.85);
    });
    later(1.25, () => {
      toggle(rows, 0, true);
      stage.setAttribute('data-view', 'ask');
      led.classList.add('is-on');
      waiting = true;
      say('On the Flipper: Allow or Deny. Press OK');
      if (touring) later(1.7, answer);
    });
  }

  // You press OK: the answer goes back along the same link.
  function answer() {
    if (!waiting) return;
    waiting = false;
    queue = [];
    pressTo = 1;
    later(0.16, () => {
      pressTo = 0;
      send(1, 0, 0.85);
      led.classList.remove('is-on');
      say('You pressed OK: Allow');
    });
    later(1.05, () => {
      stage.setAttribute('data-view', 'list');
      tools[0].textContent = '> Bash';
      say('Claude Code runs Bash');
    });
    later(2.4, () => {
      radio.classList.remove('is-on');
      next();
    });
  }

  const TOUR = [() => report(1), () => ask(), () => report(2), () => report(3), () => report(0)];
  function next() {
    if (!touring) {
      later(0.2, () => cells.forEach((cell) => cell.classList.remove('is-on')));
      return;
    }
    later(0.5, () => TOUR[step++ % TOUR.length]());
  }

  function draw() {
    if (travel) {
      const t = travel.time ? Math.min(1, (clock - travel.start) / travel.time) : 1;
      const share = travel.from + (travel.to - travel.from) * ease(t);
      const point = link.getPointAtLength(share * length);
      pulse.setAttribute('cx', point.x.toFixed(1));
      pulse.setAttribute('cy', point.y.toFixed(1));
      pulse.style.opacity = String(Math.min(1, Math.min(t, 1 - t) * 8));
      if (t >= 1) {
        travel = null;
        pulse.style.opacity = '0';
      }
    }
    okButton.setAttribute('transform', 'translate(' + (data.okDown[0] * press).toFixed(2) + ' ' + (data.okDown[1] * press).toFixed(2) + ')');
  }

  function tick(now) {
    const dt = last ? Math.min((now - last) / 1000, 1 / 30) : 1 / 60;
    last = now;
    clock += dt;
    press = still.matches ? pressTo : press + (pressTo - press) * (1 - Math.exp(-dt / 0.05));
    for (let guard = 0; guard < 8; guard++) {
      const due = queue.filter((item) => item.at <= clock);
      if (!due.length) break;
      queue = queue.filter((item) => item.at > clock);
      due.forEach((item) => item.run());
    }
    draw();
    const busy = queue.length || travel || Math.abs(press - pressTo) > 0.01;
    frame = visible && busy ? requestAnimationFrame(tick) : 0;
  }

  const run = () => {
    if (!frame && visible) {
      last = 0;
      frame = requestAnimationFrame(tick);
    }
  };

  // The reader takes over; the tour comes back a few seconds after the last touch.
  function takeOver(action) {
    touring = false;
    clearTimeout(idle);
    action();
    idle = setTimeout(() => {
      if (still.matches || waiting) return;
      touring = true;
      next();
      run();
    }, 5200);
    run();
  }

  const overPane = (event) => {
    const pane = event.target.closest('[data-pane]');
    if (pane && !waiting) takeOver(() => report(Number(pane.getAttribute('data-pane'))));
  };
  const onClick = (event) => {
    if (event.target.closest('[data-pane]') && !waiting) return;
    takeOver(() => (waiting ? answer() : ask()));
  };
  const onKey = (event) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      takeOver(() => (waiting ? answer() : ask()));
    } else if (event.key >= '1' && event.key <= String(agents.length) && !waiting) {
      takeOver(() => report(Number(event.key) - 1));
    }
  };
  panes.forEach((pane) => pane.addEventListener('pointerenter', overPane));
  stage.addEventListener('click', onClick);
  stage.addEventListener('keydown', onKey);
  if (hit) hit.style.cursor = 'pointer';

  const watcher = new IntersectionObserver(
    (entries) => {
      visible = entries[entries.length - 1].isIntersecting;
      if (visible) run();
    },
    { rootMargin: '80px 0px' },
  );
  watcher.observe(stage);

  // the resting picture: Claude Code's session is the selected row
  stage.setAttribute('data-view', 'list');
  toggle(rows, 0, true);
  if (touring) later(1.2, () => TOUR[step++ % TOUR.length]());

  return () => {
    cancelAnimationFrame(frame);
    clearTimeout(idle);
    watcher.disconnect();
    panes.forEach((pane) => pane.removeEventListener('pointerenter', overPane));
    stage.removeEventListener('click', onClick);
    stage.removeEventListener('keydown', onKey);
  };
}
