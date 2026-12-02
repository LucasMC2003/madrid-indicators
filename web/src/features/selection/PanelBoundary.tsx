"use client";
/**
 * Contains a failing side panel so the map stays usable. Panels are lazy chunks: a failed chunk load (offline, or a
 * deploy that replaced the hashes) is cached by React, so "Reintentar" reloads the page to fetch fresh chunks.
 */
import { Component, type ReactNode } from "react";
import { PanelError } from "@/features/panels/PanelStates";

interface Props {
  children: ReactNode;
}

export class PanelBoundary extends Component<Props, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error: unknown) {
    console.error("Side panel failed", error);
  }

  render() {
    return this.state.failed ? <PanelError retry={() => window.location.reload()} /> : this.props.children;
  }
}
