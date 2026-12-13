import React, { useId } from "react";

const X = 358;
const Y = 321;
const petals = [
  [25, -258, 52, -36, 15, 0.66], [89, -227, 56, -10, 30, 0.76],
  [-81, -214, 58, -27, -26, 0.76], [184, -194, 58, 30, 27, 0.79],
  [-154, -154, 58, -28, -16, 0.72], [-205, -88, 50, -43, 27, 0.69],
  [218, -116, 45, 43, 18, 0.75], [223, 25, 56, 32, -16, 0.72],
  [-222, 38, 54, -31, 9, 0.75], [-159, 111, 46, -23, -13, 0.62],
  [139, 122, 41, 8, -20, 0.66], [-64, 174, 50, -29, -9, 0.78],
  [16, 112, 47, -36, 22, 0.63],
  [38, -197, 41, 19, -16, 0.84], [-103, -114, 38, -25, 16, 0.87],
  [106, -123, 40, 14, 21, 0.88], [-47, -147, 44, 19, -21, 0.88],
  [15, -99, 31, 14, 22, 0.92], [-70, -37, 32, -13, 1, 0.84],
  [72, -34, 33, 20, 20, 0.83],
];

function line(points, close = false) {
  return points.map(([x, y], i) => (i ? "L" : "M") + x.toFixed(1) + "," + y.toFixed(1)).join("") + (close ? "Z" : "");
}

function geometry([dx, dy, width, curve, twist, ink], index) {
  const length = Math.hypot(dx, dy);
  const ax = dx / length;
  const ay = dy / length;
  const nx = -ay;
  const ny = ax;
  const steps = 29;
  const range = Array.from({ length: steps + 1 }, (_, n) => (1 - Math.cos(Math.PI * n / steps)) / 2);
  function point(t, u) {
    const belly = Math.sin(t * Math.PI);
    const widthAt = width * Math.pow(belly, 0.57) * (0.69 + t * 0.48);
    const bend = curve * belly + 7 * Math.sin(t * Math.PI * 2);
    const rib = u * widthAt;
    const cup = (1 - u * u) * Math.sin(t * Math.PI) * width * 0.23;
    const curl = u * Math.abs(u) * twist * belly * (t - 0.16);
    const tilt = belly * t * twist * u * 0.54;
    return [X + dx * t + nx * (bend + rib + curl) + ax * (cup + tilt),
      Y + dy * t + ny * (bend + rib + curl) + ay * (cup + tilt)];
  }
  const angle = Math.atan2(dy, dx) * 180 / Math.PI;
  const turn = ((-80 - angle + 540) % 360) - 180;
  return {
    index, ink, turn: turn * 0.72 + (index % 3 - 1) * 7,
    silhouette: line([...range.map(t => point(t, -1)), ...range.toReversed().map(t => point(t, 1))], true),
    strands: Array.from({ length: index < 13 ? 33 : 25 }, (_, n) => {
      const u = -1 + 2 * n / (index < 13 ? 32 : 24);
      return line(range.map(t => point(t, u + Math.sin(t * 10 + index * 2 + n * 0.17) * 0.018 * (1 - u * u))));
    }).join(""),
    rings: Array.from({ length: 15 }, (_, n) => {
      const t = (n + 1) / 17;
      return line(Array.from({ length: 17 }, (_, k) => point(t + (k / 16 - .5) * (t * (1 - t)) * .14, -1 + k / 8)));
    }).join(""),
  };
}

const shapes = petals.map(geometry);

export function Flower({ animate = false, small = false, stage = 4, className = "" }) {
  const prefix = useId().replaceAll(":", "");
  const wash = prefix + "-wash";
  const ink = prefix + "-ink";
  const bloom = prefix + "-bloom";
  const fade = prefix + "-fade";
  if (small) {
    return <svg className={"small-flower " + className} viewBox="0 0 42 42" aria-hidden="true">
      {[[-70, 0], [-38, 1], [0, 2], [38, 1], [70, 0]].map(([angle, lift]) =>
        <path key={angle} d="M21 28C11 20 14 10 21 6c7 5 10 14 0 22Z"
          transform={'rotate(' + angle * (0.3 + stage * 0.175) + ' 21 28)'}
          fill={lift === 2 ? "#f0e8ff" : "none"} stroke="#7643bd" strokeWidth="1" />)}
      <circle cx="21" cy="28" r="3.1" fill="#7a36df" />
      <path d="M21 30c1 4 2 5 2 8" fill="none" stroke="#7643bd" strokeWidth="1" />
    </svg>;
  }
  return <svg className={"hero-flower " + (animate ? "bloom " : "") + className} viewBox="50 26 575 555"
    role="img" aria-label="A black wireframe flower with a violet center">
    <defs>
      <radialGradient id={wash} cx="57%" cy="64%" r="45%">
        <stop offset="0" stopColor="#9e64ff" stopOpacity=".18" />
        <stop offset=".72" stopColor="#bd9af5" stopOpacity=".07" />
        <stop offset="1" stopColor="#eaddff" stopOpacity="0" />
      </radialGradient>
      <radialGradient id={bloom} gradientUnits="userSpaceOnUse" cx="349" cy="307" r="97">
        <stop offset="0" stopColor="#7d2dff" stopOpacity=".84" />
        <stop offset=".31" stopColor="#8940fa" stopOpacity=".56" />
        <stop offset=".69" stopColor="#ac71ff" stopOpacity=".22" />
        <stop offset="1" stopColor="#dfc3ff" stopOpacity="0" />
      </radialGradient>
      <radialGradient id={ink} gradientUnits="userSpaceOnUse" cx="358" cy="321" r="242">
        <stop offset="0" stopColor="#261439" />
        <stop offset=".38" stopColor="#241933" />
        <stop offset=".73" stopColor="#39333c" />
        <stop offset="1" stopColor="#322d36" />
      </radialGradient>
      <linearGradient id={fade} gradientUnits="userSpaceOnUse" x1="392" y1="358" x2="476" y2="558">
        <stop offset="0" stopColor="#22202a" /><stop offset=".86" stopColor="#28242e" />
        <stop offset="1" stopColor="#4c4554" stopOpacity=".73" />
      </linearGradient>
    </defs>
    <ellipse cx="350" cy="288" rx="267" ry="223" fill={'url(#' + wash + ')'} />
    <g fill="none" stroke={'url(#' + fade + ')'}>
      {Array.from({ length: 12 }, (_, index) => <path key={index}
        d={'M' + (359 + index * .55) + ',' + (327 + index * .55) + ' C ' + (399 + index * .54) +
          ',374 ' + (420 + index * 1.35) + ',438 ' + (431 + index * 1.12) + ',588'}
        strokeWidth={index === 0 || index === 11 ? 1.15 : .56} opacity={.73} />)}
    </g>
    {shapes.map((shape, index) => <React.Fragment key={index}>
      {index === 13 && <ellipse className="flower-glow" cx="350" cy="307" rx="105" ry="93" fill={'url(#' + bloom + ')'} />}
      <g className="flower-petal" style={{ "--petal-rotation": shape.turn + "deg", "--petal-delay": (index * 24 + 80) + "ms" }}
        fill="none" stroke={'url(#' + ink + ')'}>
        <path d={shape.silhouette} fill="#f0e9f7" fillOpacity={index < 13 ? .075 : .10}
          strokeWidth={index < 13 ? 1.02 : 1.12} opacity={shape.ink} />
        <path d={shape.strands} strokeWidth={index < 13 ? .60 : .67} opacity={shape.ink * .74} />
        <path d={shape.rings} strokeWidth=".46" opacity={shape.ink * .55} />
      </g>
    </React.Fragment>)}
    <g className="flower-heart" fill="none" stroke="#392153" strokeWidth=".78">
      {Array.from({ length: 30 }, (_, index) => {
        const a = Math.PI * (1.04 + index * .032);
        const dist = 25 + 23 * ((index * 11) % 13) / 13;
        const x = X + Math.cos(a) * dist;
        const y = Y + Math.sin(a) * dist;
        return <g key={index} opacity={.55 + index % 4 * .085}>
          <path d={'M' + X + ',' + Y + 'Q' + ((x + X) / 2 - 6) + ',' + ((y + Y) / 2 - 8) + ' ' + x + ',' + y} />
          <ellipse cx={x} cy={y} rx="1.9" ry="2.6" fill={index % 4 === 0 ? "#6d28d9" : "#422559"} />
        </g>;
      })}
    </g>
  </svg>;
}
