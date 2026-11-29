import { AbsoluteFill, staticFile } from "remotion";
import { Audio } from "@remotion/media";
import { SubtitulosPalabra } from "./SubtitulosPalabra";
import captions from "./captions.json";

export const Subtitulos: React.FC = () => (
  <AbsoluteFill style={{ backgroundColor: "#0B0D12" }}>
    <Audio src={staticFile("voz.wav")} />
    <SubtitulosPalabra captions={captions} porGrupo={4} acento="#FF6B2C" />
  </AbsoluteFill>
);
