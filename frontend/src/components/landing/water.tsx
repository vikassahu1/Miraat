"use client";

import { useEffect, useRef, type RefObject } from "react";

const MAX_DROPS = 8;
const DROP_LIFE_S = 5;
const DROP_GAP_MS = 130;
const FIRST_DROP_DELAY_MS = 1200;
const MAX_CANVAS_WIDTH = 1600;

const VERTEX = `
attribute vec2 position;
varying vec2 place;
void main() {
  place = position * 0.5 + 0.5;
  gl_Position = vec4(position, 0.0, 1.0);
}`;

const FRAGMENT = `
precision highp float;
varying vec2 place;
uniform sampler2D photo;
uniform float shore;
uniform float time;
uniform vec3 drops[${MAX_DROPS}];

void main() {
  vec2 at = vec2(place.x, mix(1.0, shore, place.y));
  vec2 push = vec2(0.0);
  float height = 0.0;

  for (int i = 0; i < ${MAX_DROPS}; i++) {
    float age = time - drops[i].z;
    if (age < 0.0 || age > ${DROP_LIFE_S}.0) continue;
    // Rings look flat because the lake is seen from the shore.
    vec2 away = (at - drops[i].xy) * vec2(1.33, 3.4);
    float far = length(away);
    float ring = far - age * 0.16;
    float wave = sin(ring * 85.0) * exp(-pow(ring * 11.0, 2.0)) * exp(-age * 0.8);
    push += normalize(away + 0.0001) * wave;
    height += wave;
  }

  // The jetty and the canoes are not water, so they hold still.
  float jetty = smoothstep(0.86, 0.9, at.x) * smoothstep(0.6, 0.63, at.y);
  float canoes = smoothstep(0.5, 0.56, at.x) * smoothstep(0.76, 0.81, at.y);
  float still = 1.0 - max(jetty, canoes);

  vec2 bent = at + push * vec2(0.008, 0.012) * still;
  bent.y = max(bent.y, shore);
  vec3 color = texture2D(photo, bent).rgb + height * 0.07 * still;
  float shown = smoothstep(0.01, 0.12, length(push)) * still;
  gl_FragColor = vec4(color * shown, shown);
}`;

function buildProgram(gl: WebGLRenderingContext) {
  const program = gl.createProgram();
  for (const [type, source] of [
    [gl.VERTEX_SHADER, VERTEX],
    [gl.FRAGMENT_SHADER, FRAGMENT],
  ] as const) {
    const shader = gl.createShader(type);
    if (!shader) {
      return null;
    }
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  }
  gl.linkProgram(program);
  return gl.getProgramParameter(program, gl.LINK_STATUS) ? program : null;
}

/** Returns a function that starts a ring at a point on the photo, or null without WebGL. */
function createWater(canvas: HTMLCanvasElement, photo: HTMLImageElement, shore: number) {
  const gl = canvas.getContext("webgl");
  const program = gl && buildProgram(gl);
  if (!gl || !program) {
    return null;
  }

  canvas.width = Math.min(canvas.clientWidth, MAX_CANVAS_WIDTH);
  canvas.height = Math.round((canvas.width * canvas.clientHeight) / canvas.clientWidth);
  gl.viewport(0, 0, canvas.width, canvas.height);
  gl.useProgram(program);

  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  const position = gl.getAttribLocation(program, "position");
  gl.enableVertexAttribArray(position);
  gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);

  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, photo);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);

  gl.uniform1f(gl.getUniformLocation(program, "shore"), shore);
  const timeAt = gl.getUniformLocation(program, "time");
  const dropsAt = gl.getUniformLocation(program, "drops");

  const drops = new Float32Array(MAX_DROPS * 3).fill(-100);
  const startedAt = performance.now();
  const now = () => (performance.now() - startedAt) / 1000;
  let next = 0;
  let lastDrop = 0;
  let frame = 0;

  const draw = () => {
    gl.uniform1f(timeAt, now());
    gl.uniform3fv(dropsAt, drops);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    // Still water needs no drawing, so the loop ends with the last ring.
    frame = now() - lastDrop < DROP_LIFE_S ? requestAnimationFrame(draw) : 0;
  };

  return {
    drop(x: number, y: number) {
      lastDrop = now();
      drops.set([x, y, lastDrop], next * 3);
      next = (next + 1) % MAX_DROPS;
      frame ||= requestAnimationFrame(draw);
    },
    stop: () => cancelAnimationFrame(frame),
  };
}

type WaterProps = {
  photoRef: RefObject<HTMLImageElement | null>;
  /** Where the water starts, as a share of the photo's height. */
  shore: number;
};

/** Rings spread over the photo's water where the pointer moves. Without WebGL the photo stays. */
export function Water({ photoRef, shore }: WaterProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const photo = photoRef.current;
    const area = canvas?.closest("section");
    if (!canvas || !photo || !area || matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;
    }

    let water: ReturnType<typeof createWater> = null;
    let lastMove = 0;

    const onPointer = (event: PointerEvent) => {
      const box = canvas.getBoundingClientRect();
      const y = (event.clientY - box.top) / box.height;
      if (y < 0 || event.timeStamp - lastMove < DROP_GAP_MS) {
        return;
      }
      lastMove = event.timeStamp;
      water?.drop((event.clientX - box.left) / box.width, shore + y * (1 - shore));
    };

    const timer = setTimeout(async () => {
      await photo.decode().catch(() => undefined);
      if (canvas.isConnected && photo.naturalWidth > 0) {
        water = createWater(canvas, photo, shore);
        water?.drop(0.42, 0.7);
      }
    }, FIRST_DROP_DELAY_MS);
    area.addEventListener("pointermove", onPointer);
    area.addEventListener("pointerdown", onPointer);

    return () => {
      clearTimeout(timer);
      water?.stop();
      area.removeEventListener("pointermove", onPointer);
      area.removeEventListener("pointerdown", onPointer);
    };
  }, [photoRef, shore]);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden
      className="pointer-events-none absolute inset-x-0 bottom-0 w-full"
      style={{ height: `${(1 - shore) * 100}%` }}
    />
  );
}
