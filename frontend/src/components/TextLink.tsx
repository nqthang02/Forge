import type { AnchorHTMLAttributes, ReactNode } from "react";
import { Link } from "react-router-dom";
import { Icon } from "./Icon";

export type TextLinkEffect = "slide" | "center" | "wavy" | "arrow";

const EFFECT_CLASS: Record<TextLinkEffect, string> = {
  slide: "link-slide",
  center: "link-center",
  wavy: "link-wavy",
  arrow: "link-arrow",
};

const FOCUS_RING =
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-1 rounded-sm";

export interface TextLinkProps extends Omit<AnchorHTMLAttributes<HTMLAnchorElement>, "href"> {
  to?: string;
  href?: string;
  effect?: TextLinkEffect;
  external?: boolean;
  className?: string;
  children: ReactNode;
}

export function TextLink({
  to,
  href,
  effect = "slide",
  external = false,
  className = "",
  children,
  target,
  rel,
  ...rest
}: TextLinkProps) {
  const classes = [EFFECT_CLASS[effect], FOCUS_RING, className].filter(Boolean).join(" ");
  const trailing = external ? (
    <Icon name="external" size={14} />
  ) : effect === "arrow" ? (
    <Icon name="arrow-right" size={14} className="link-arrow-icon" />
  ) : null;

  if (href !== undefined || external) {
    return (
      <a
        href={href}
        target={external ? "_blank" : target}
        rel={external ? "noreferrer" : rel}
        className={classes}
        {...rest}
      >
        {children}
        {trailing}
      </a>
    );
  }

  return (
    <Link to={to ?? "#"} className={classes} {...rest}>
      {children}
      {trailing}
    </Link>
  );
}
