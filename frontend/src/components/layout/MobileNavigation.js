"use client";

import { useEffect } from "react";
import Modal from "@/components/ui/Modal";
import { DashboardNavigation } from "./Sidebar";

export default function MobileNavigation({ onClose }) {
  useEffect(() => {
    const desktop = window.matchMedia("(min-width: 64rem)");
    function closeOnDesktop(event) {
      if (event.matches) onClose();
    }
    desktop.addEventListener("change", closeOnDesktop);
    return () => desktop.removeEventListener("change", closeOnDesktop);
  }, [onClose]);

  return (
    <Modal title="Jashn-Mate navigation" className="jm-drawer" onClose={onClose}>
      <DashboardNavigation onNavigate={onClose} />
    </Modal>
  );
}
