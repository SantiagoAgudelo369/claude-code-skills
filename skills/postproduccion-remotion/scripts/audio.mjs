/**
 * Masterizado de audio para video social.
 *
 * Hace dos pasadas de `loudnorm` (EBU R128), que es como se normaliza en
 * serio: la primera mide el archivo, la segunda corrige con esas medidas. Una
 * sola pasada trabaja a ciegas y deja el nivel desparejo entre clips.
 *
 * Objetivo -14 LUFS, que es a lo que normalizan YouTube, Instagram y TikTok.
 * Subir mas no suena mas fuerte en la plataforma, solo se come el margen.
 *
 * Uso: node postpro/audio.mjs entrada.mp4 salida.mp4 [--denoise] [--lufs -14]
 */
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { resolve } from "node:path";

const ff = (args) => {
  const r = spawnSync("ffmpeg", args, { encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });
  return `${r.stdout ?? ""}${r.stderr ?? ""}`;
};

const TP = -1.5;  // true peak, margen para que el codec no recorte
const LRA = 11;   // rango dinamico

export const medir = (archivo, lufs = -14) => {
  const salida = ff([
    "-hide_banner", "-i", archivo, "-map", "0:a",
    "-af", `loudnorm=I=${lufs}:TP=${TP}:LRA=${LRA}:print_format=json`,
    "-f", "null", "-",
  ]);
  const bloque = salida.slice(salida.lastIndexOf("{"), salida.lastIndexOf("}") + 1);
  return JSON.parse(bloque);
};

export const masterizar = (entrada, salida, { lufs = -14, denoise = false } = {}) => {
  const m = medir(entrada, lufs);

  const cadena = [
    denoise ? "afftdn=nf=-25" : null,
    `loudnorm=I=${lufs}:TP=${TP}:LRA=${LRA}` +
      `:measured_I=${m.input_i}:measured_TP=${m.input_tp}` +
      `:measured_LRA=${m.input_lra}:measured_thresh=${m.input_thresh}` +
      `:offset=${m.target_offset}:linear=true`,
  ].filter(Boolean).join(",");

  ff([
    "-hide_banner", "-y", "-i", entrada,
    "-af", cadena,
    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
    salida,
  ]);

  return { antes: m, despues: medir(salida, lufs) };
};

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) {
  const [entrada, salida] = process.argv.slice(2).filter((a) => !a.startsWith("--"));
  if (!entrada || !salida) {
    console.error("uso: node postpro/audio.mjs entrada.mp4 salida.mp4 [--denoise] [--lufs -14]");
    process.exit(1);
  }
  const denoise = process.argv.includes("--denoise");
  const i = process.argv.indexOf("--lufs");
  const lufs = i > -1 ? Number(process.argv[i + 1]) : -14;

  const { antes, despues } = masterizar(entrada, salida, { lufs, denoise });
  console.log(`objetivo   ${lufs} LUFS${denoise ? " + reduccion de ruido" : ""}`);
  console.log(`antes      ${Number(antes.input_i).toFixed(1)} LUFS | pico ${Number(antes.input_tp).toFixed(1)} dBTP`);
  console.log(`despues    ${Number(despues.input_i).toFixed(1)} LUFS | pico ${Number(despues.input_tp).toFixed(1)} dBTP`);
  console.log(`salida     ${salida}`);
}
