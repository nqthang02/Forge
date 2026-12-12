// Mascot "Kamran" (gói page-mascot): đầu nhìn theo con trỏ, bấm vào thì chớp mắt / thả tim; tự tắt theo dõi khi không có
// chuột (cảm ứng) và tôn trọng prefers-reduced-motion. Hai sprite sheet nằm ở public/mascots.
import { Mascot } from "page-mascot";

const DIRECTIONS = `${import.meta.env.BASE_URL}mascots/kamran-directions.webp`;
const REACTIONS = `${import.meta.env.BASE_URL}mascots/kamran-reactions.webp`;

export function ForgeMascot({ size = 96, className = "" }: { size?: number; className?: string }) {
  return (
    <Mascot
      directions={DIRECTIONS}
      reactions={REACTIONS}
      size={size}
      label="mascot LabelForge"
      className={`rounded-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${className}`}
    />
  );
}
