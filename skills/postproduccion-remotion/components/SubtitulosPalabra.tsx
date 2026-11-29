/**
 * Subtitulos palabra por palabra, con la palabra activa resaltada.
 *
 * Consume el JSON que produce `postpro/transcribir.py` (faster-whisper con
 * marcas por palabra).
 *
 * Por que no se usan `word-captions` ni `karaoke-captions` de snapcn: los dos
 * calculan su linea base con `getBoundingClientRect`. Durante el render
 * Remotion tiene el arbol desplazado a y = -999999, la medicion sale inservible
 * y el subtitulo no se pinta. Medido el 31-ago-2026: renderizan un frame vacio
 * incluso con sus props por defecto. Aca no se mide nada, la posicion sale del
 * layout.
 */
import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";

export type Palabra = {
  text: string;
  startMs: number;
  endMs: number;
};

export type SubtitulosProps = {
  captions: Palabra[];
  /** cuantas palabras se ven a la vez cuando NO se corta por pausa */
  porGrupo?: number;
  /**
   * Si se pasa, los grupos se cierran donde el que habla respira: un hueco de
   * al menos estos milisegundos entre dos palabras, o una palabra que cierra
   * frase. Es lo que hace que el subtitulo se lea como se dijo y no en tajadas
   * de N palabras que parten la idea al medio.
   */
  pausaMs?: number;
  /** tope de palabras por grupo cuando se corta por pausa */
  maxPorGrupo?: number;
  fontSize?: number;
  color?: string;
  acento?: string;
  /** distancia al borde de abajo, en px. En 9:16 Instagram tapa ~320px */
  margenInferior?: number;
  mayusculas?: boolean;
};

export const SubtitulosPalabra: React.FC<SubtitulosProps> = ({
  captions,
  porGrupo = 4,
  pausaMs,
  maxPorGrupo = 6,
  fontSize = 62,
  color = "#FFFFFF",
  acento = "#FF6B2C",
  margenInferior = 340,
  mayusculas = false,
}) => {
  const frame = useCurrentFrame();
  const { fps, width } = useVideoConfig();
  const ms = (frame / fps) * 1000;

  const grupos = React.useMemo(() => {
    const g: Palabra[][] = [];
    if (!captions.length) return g;
    if (!pausaMs) {
      for (let i = 0; i < captions.length; i += porGrupo) {
        g.push(captions.slice(i, i + porGrupo));
      }
      return g;
    }
    let actual: Palabra[] = [captions[0]];
    for (let i = 1; i < captions.length; i++) {
      const prev = captions[i - 1];
      const w = captions[i];
      const hueco = w.startMs - prev.endMs;
      const cierraFrase = /[.,;:?!]$/.test(prev.text.trim());
      const lleno = actual.length >= maxPorGrupo;
      if (lleno || hueco >= pausaMs || (cierraFrase && actual.length >= 2)) {
        g.push(actual);
        actual = [];
      }
      actual.push(w);
    }
    if (actual.length) g.push(actual);
    // Huerfanos: si el tope de palabras dejo una sola palabra colgando y no hay
    // pausa real antes de ella, se devuelve al grupo anterior. Si no, se lee
    // "arriesga su pellejo y su" / "profesion." y la frase queda partida al medio.
    for (let i = g.length - 1; i > 0; i--) {
      const solo = g[i];
      const prev = g[i - 1];
      if (solo.length !== 1) continue;
      const hueco = solo[0].startMs - prev[prev.length - 1].endMs;
      if (hueco >= pausaMs) continue;
      prev.push(solo[0]);
      g.splice(i, 1);
    }
    return g;
  }, [captions, porGrupo, pausaMs, maxPorGrupo]);

  // Se muestra el ultimo grupo que ya empezo, y se sostiene un momento despues
  // de la ultima palabra. Si solo se mostrara mientras suena, el subtitulo
  // parpadearia en cada respiracion.
  const grupo = React.useMemo(() => {
    let elegido: Palabra[] | undefined;
    for (const g of grupos) {
      if (ms >= g[0].startMs) elegido = g;
      else break;
    }
    if (!elegido) return undefined;
    if (ms > elegido[elegido.length - 1].endMs + 700) return undefined;
    return elegido;
  }, [grupos, ms]);

  if (!grupo) return null;

  return (
    <AbsoluteFill
      style={{
        justifyContent: "flex-end",
        alignItems: "center",
        paddingBottom: margenInferior,
        paddingLeft: width * 0.07,
        paddingRight: width * 0.07,
      }}
    >
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          gap: `${fontSize * 0.28}px`,
          fontFamily: "Inter, Segoe UI, system-ui, sans-serif",
          fontSize,
          fontWeight: 800,
          lineHeight: 1.18,
          textAlign: "center",
        }}
      >
        {grupo.map((p, i) => {
          const activa = ms >= p.startMs && ms < p.endMs;
          const texto = p.text.trim();
          return (
            <span
              key={`${p.startMs}-${i}`}
              style={{
                color: activa ? acento : color,
                // sombra dura para que se lea sobre cualquier fondo
                textShadow:
                  "0 0 12px rgba(0,0,0,0.85), 0 3px 0 rgba(0,0,0,0.9)",
                scale: activa ? "1.06" : "1",
                display: "inline-block",
              }}
            >
              {mayusculas ? texto.toUpperCase() : texto}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
