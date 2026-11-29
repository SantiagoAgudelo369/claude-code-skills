/**
 * Auto pan & zoom estilo Screen Studio, portado a Remotion.
 *
 * Las constantes salen del trabajo de ingenieria inversa de
 * pavelbely/auto-pan-zoom-algorithm, que las midio por analisis de frames y
 * despues las confirmo contra el payload `zoomData` real de la herramienta
 * comercial. No son estimadas.
 */
import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";

export const AUTO_ZOOM = {
  /** zoomScale confirmado: identico en los 4 eventos medidos */
  SCALE_MAX: 1.5,
  /** zoomInDuration en segundos */
  T_IN: 1.333,
  /** hold fijo */
  HOLD: 2.0,
  /** zoomOutDuration · la entrada dura el doble que la salida */
  T_OUT: 0.667,
  /** un zoom nuevo no arranca hasta 3.2s despues de que termino el anterior */
  COOLDOWN: 3.2,
  /** margen interno para que el clic no quede pegado al borde */
  SAFE_INSET: 0.1,
} as const;

/** Un clic de la grabacion. x,y normalizados [0,1] con origen arriba a la izquierda. */
export type ClickEvent = {
  timeInSeconds: number;
  x: number;
  y: number;
};

export type ZoomSegment = {
  start: number;
  end: number;
  focusX: number;
  focusY: number;
};

const clamp = (v: number, lo: number, hi: number) =>
  Math.min(Math.max(v, lo), hi);

/** smoothstep: arranque lento, medio empinado, aterrizaje suave, sin rebote */
const ease = (p: number) => {
  const c = clamp(p, 0, 1);
  return c * c * (3 - 2 * c);
};

const WINDOW = AUTO_ZOOM.T_IN + AUTO_ZOOM.HOLD + AUTO_ZOOM.T_OUT; // 4.0s

/**
 * Convierte la lista cruda de clics en segmentos de zoom.
 *
 * La regla que de verdad filtra es la cadencia: como maximo un zoom cada
 * ~7.2s (ventana de 4s mas 3.2s de enfriamiento). Los clics que caen dentro
 * de una ventana viva o de su enfriamiento se descartan. En la medicion
 * original 30 clics se volvieron 5 zooms.
 */
export const planZooms = (clicks: ClickEvent[]): ZoomSegment[] => {
  const ordenados = [...clicks].sort(
    (a, b) => a.timeInSeconds - b.timeInSeconds,
  );
  const segmentos: ZoomSegment[] = [];
  let libreDesde = -Infinity;

  for (const c of ordenados) {
    if (c.timeInSeconds < libreDesde) continue;
    segmentos.push({
      start: c.timeInSeconds,
      end: c.timeInSeconds + WINDOW,
      focusX: clamp(c.x, 0, 1),
      focusY: clamp(c.y, 0, 1),
    });
    libreDesde = c.timeInSeconds + WINDOW + AUTO_ZOOM.COOLDOWN;
  }

  return segmentos;
};

/** Escala en un instante dado. La curva va sobre la escala, nunca sobre la posicion. */
export const scaleAt = (t: number, seg: ZoomSegment): number => {
  const d = t - seg.start;
  const amplitud = AUTO_ZOOM.SCALE_MAX - 1;

  if (d < 0) return 1;
  if (d < AUTO_ZOOM.T_IN) return 1 + amplitud * ease(d / AUTO_ZOOM.T_IN);
  if (d < AUTO_ZOOM.T_IN + AUTO_ZOOM.HOLD) return AUTO_ZOOM.SCALE_MAX;
  if (d < WINDOW) {
    const p = (d - AUTO_ZOOM.T_IN - AUTO_ZOOM.HOLD) / AUTO_ZOOM.T_OUT;
    return AUTO_ZOOM.SCALE_MAX - amplitud * ease(p);
  }
  return 1;
};

/**
 * Centro de camara ya recortado contra el borde del cuadro.
 *
 * Es la regla que garantiza que el clic nunca se sale: se elige el foco y
 * despues se obliga al rectangulo de camara a quedar dentro de [0,1].
 */
export const cameraCenter = (scale: number, focusX: number, focusY: number) => {
  const w = 1 / scale;
  const mitad = w / 2;
  return {
    cx: clamp(focusX, mitad, 1 - mitad),
    cy: clamp(focusY, mitad, 1 - mitad),
  };
};

/** Estado de camara para un frame. Exportado para poder probarlo sin render. */
export const cameraAt = (
  timeInSeconds: number,
  segmentos: ZoomSegment[],
): { scale: number; cx: number; cy: number } => {
  const activo = segmentos.find(
    (s) => timeInSeconds >= s.start && timeInSeconds < s.end,
  );
  if (!activo) return { scale: 1, cx: 0.5, cy: 0.5 };

  const scale = scaleAt(timeInSeconds, activo);
  const { cx, cy } = cameraCenter(scale, activo.focusX, activo.focusY);
  return { scale, cx, cy };
};

export type AutoZoomProps = {
  clicks: ClickEvent[];
  children: React.ReactNode;
};

export const AutoZoom: React.FC<AutoZoomProps> = ({ clicks, children }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const segmentos = React.useMemo(() => planZooms(clicks), [clicks]);
  const { scale, cx, cy } = cameraAt(frame / fps, segmentos);

  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <AbsoluteFill
        style={{
          scale: String(scale),
          translate: `${(0.5 - cx) * 100}% ${(0.5 - cy) * 100}%`,
        }}
      >
        {children}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
