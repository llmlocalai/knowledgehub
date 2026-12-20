"use client";
import { Component, type ReactNode } from "react";

// If WebGL is missing or the GPU context is lost, keep the page and show a static fallback
// instead of letting the 3D scene take the whole route down.
export function hasWebGL() {
  try {
    const c = document.createElement("canvas");
    return !!(c.getContext("webgl2") || c.getContext("webgl"));
  } catch {
    return false;
  }
}

export class SceneBoundary extends Component<{ fallback: ReactNode; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  componentDidCatch(e: unknown) {
    console.warn("3D scene disabled:", e);
  }
  render() {
    return this.state.failed ? this.props.fallback : this.props.children;
  }
}
