/**
 * Censura de datos sensibles.
 *
 * Dos piezas, para los dos casos reales:
 *
 *   `<Censurado>`  el dato lo pinta la composicion (una pantalla armada en
 *                  React). Se envuelve el texto y el bloque se dibuja encima,
 *                  en el mismo flujo. Sin medir nada, asi que no puede quedar
 *                  corrido ni llegar tarde.
 *
 *   `<Censura>`    el dato viene dentro de un video ya grabado. Ahi toca dar
 *                  las coordenadas normalizadas a mano.
 *
 * Dos cosas medidas el 31-ago-2026 que conviene no repetir:
 *
 *   `pixelate-region` de remocn no sirve en render headless. Aplica el mosaico
 *   con un shader sobre HtmlInCanvas y pinta antes de que el HTML se rasterice
 *   (`"canvas-presentation: filter paint" handle was cleared after 9ms`). El
 *   dato sale legible.
 *
 *   Medir con `getBoundingClientRect` tampoco sirve: durante el render Remotion
 *   tiene el arbol desplazado a y = -999999, y un `AbsoluteFill` con ref mide
 *   0x0. Las coordenadas salen negativas o NaN.
 *
 * Sobre el modo: para datos personales va `solido`. El desenfoque y el mosaico
 * se revierten con deconvolucion, sirven para estetica y no para proteger.
 */
import React from "react";
import { AbsoluteFill } from "remotion";

export type Region = { x: number; y: number; width: number; height: number };
export type ModoCensura = "solido" | "mosaico" | "desenfoque";

const estiloDeModo = (
  modo: ModoCensura,
  color: string,
  intensidad: number,
): React.CSSProperties => {
  if (modo === "solido") return { backgroundColor: color };
  if (modo === "desenfoque") return { backdropFilter: `blur(${intensidad}px)` };
  return {
    backdropFilter: `blur(${Math.max(2, intensidad / 3)}px) contrast(1.4)`,
    imageRendering: "pixelated",
  };
};

export type CensuradoProps = {
  children: React.ReactNode;
  modo?: ModoCensura;
  color?: string;
  intensidad?: number;
  /** margen alrededor del texto, en px */
  padding?: number;
};

/**
 * Tapa el contenido que envuelve. El texto se mantiene en el arbol con
 * `visibility: hidden` para que el layout no se mueva, y el bloque se pinta
 * exactamente encima.
 */
export const Censurado: React.FC<CensuradoProps> = ({
  children,
  modo = "solido",
  color = "#1B1F29",
  intensidad = 14,
  padding = 6,
}) => (
  <span style={{ position: "relative", display: "inline-block" }}>
    <span style={{ visibility: modo === "solido" ? "hidden" : "visible" }}>
      {children}
    </span>
    <span
      aria-hidden
      style={{
        position: "absolute",
        left: -padding,
        top: -padding,
        right: -padding,
        bottom: -padding,
        borderRadius: 6,
        ...estiloDeModo(modo, color, intensidad),
      }}
    />
  </span>
);

export type CensuraProps = {
  regions: Region[];
  modo?: ModoCensura;
  color?: string;
  intensidad?: number;
  children: React.ReactNode;
};

/** Para video grabado: coordenadas normalizadas [0,1], origen arriba a la izquierda. */
export const Censura: React.FC<CensuraProps> = ({
  regions,
  modo = "solido",
  color = "#1B1F29",
  intensidad = 14,
  children,
}) => (
  <AbsoluteFill>
    {children}
    {regions.map((r, i) => (
      <div
        key={`${r.x}-${r.y}-${i}`}
        style={{
          position: "absolute",
          left: `${r.x * 100}%`,
          top: `${r.y * 100}%`,
          width: `${r.width * 100}%`,
          height: `${r.height * 100}%`,
          borderRadius: 6,
          ...estiloDeModo(modo, color, intensidad),
        }}
      />
    ))}
  </AbsoluteFill>
);
