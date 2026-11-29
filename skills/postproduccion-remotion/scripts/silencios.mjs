/**
 * Detecta silencios con umbral adaptativo y devuelve los tramos con voz.
 *
 * Dos pasos, como manda el metodo de EBU R128:
 *   1. `loudnorm` en modo json da el `input_thresh` real del archivo.
 *   2. Ese valor entra como `noise` de `silencedetect`.
 *
 * Un umbral fijo (-30dB y esas cosas) falla apenas cambia el microfono o la
 * sala. El adaptativo se calibra solo con cada archivo.
 *
 * Uso: node postpro/silencios.mjs public/video.mp4 [duracionMinima]
 */
import { execFileSync, spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { resolve } from "node:path";

// ffmpeg escribe el analisis en stderr, asi que hay que leer los dos flujos.
const ff = (args) => {
  const r = spawnSync("ffmpeg", args, { encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });
  return `${r.stdout ?? ""}${r.stderr ?? ""}`;
};

export const medirUmbral = (archivo) => {
  const salida = ff([
    "-hide_banner", "-i", archivo, "-map", "0:a",
    "-af", "loudnorm=print_format=json", "-f", "null", "-",
  ]);
  const bloque = salida.slice(salida.lastIndexOf("{"), salida.lastIndexOf("}") + 1);
  const json = JSON.parse(bloque);
  return {
    integrada: Number(json.input_i),
    umbral: Number(json.input_thresh),
  };
};

export const detectarSilencios = (archivo, umbral, duracionMinima = 0.5) => {
  const salida = ff([
    "-hide_banner", "-i", archivo, "-map", "0:a",
    "-af", `silencedetect=noise=${umbral}dB:d=${duracionMinima}`,
    "-f", "null", "-",
  ]);
  const silencios = [];
  let inicio = null;
  for (const linea of salida.split(/\r?\n/)) {
    const s = linea.match(/silence_start:\s*(-?[\d.]+)/);
    if (s) inicio = Math.max(0, Number(s[1]));
    const e = linea.match(/silence_end:\s*([\d.]+)/);
    if (e && inicio !== null) {
      silencios.push({ inicio, fin: Number(e[1]) });
      inicio = null;
    }
  }
  return silencios;
};

export const duracion = (archivo) =>
  Number(
    execFileSync(
      "ffprobe",
      ["-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", archivo],
      { encoding: "utf8" },
    ).trim(),
  );

/** Invierte los silencios: devuelve los tramos que si tienen contenido. */
export const tramosConVoz = (silencios, total, margen = 0.12) => {
  const tramos = [];
  let cursor = 0;
  for (const s of silencios) {
    if (s.inicio - cursor > 0.05) {
      tramos.push({ inicio: Math.max(0, cursor - margen), fin: s.inicio + margen });
    }
    cursor = s.fin;
  }
  if (total - cursor > 0.05) {
    tramos.push({ inicio: Math.max(0, cursor - margen), fin: total });
  }
  return tramos;
};

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) {
  const archivo = process.argv[2];
  if (!archivo) {
    console.error("uso: node postpro/silencios.mjs <archivo> [duracionMinima]");
    process.exit(1);
  }
  const dmin = Number(process.argv[3] ?? 0.5);
  const { integrada, umbral } = medirUmbral(archivo);
  const total = duracion(archivo);
  const silencios = detectarSilencios(archivo, umbral, dmin);
  const voz = tramosConVoz(silencios, total);
  const util = voz.reduce((a, t) => a + (t.fin - t.inicio), 0);

  console.log(`archivo    ${archivo}`);
  console.log(`duracion   ${total.toFixed(2)}s`);
  console.log(`loudness   ${integrada.toFixed(1)} LUFS | umbral ${umbral.toFixed(1)} dB`);
  console.log(`silencios  ${silencios.length}`);
  for (const s of silencios) {
    console.log(`   ${s.inicio.toFixed(2)}s -> ${s.fin.toFixed(2)}s  (${(s.fin - s.inicio).toFixed(2)}s)`);
  }
  console.log(`con voz    ${voz.length} tramos, ${util.toFixed(2)}s utiles (${((util / total) * 100).toFixed(0)}%)`);
}
