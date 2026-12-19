"use client";

import { useEffect, useId, useRef } from "react";
import { X } from "lucide-react";
import Button from "./Button";

export default function Modal({ title, onClose, children, className = "" }) {
  const dialogRef = useRef(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = dialogRef.current;
    const opener = document.activeElement;
    dialog.showModal();
    return () => {
      dialog.close();
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus();
    };
  }, []);

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      className={"jm-modal " + className}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          const { left, right, top, bottom } = event.currentTarget.getBoundingClientRect();
          if (event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom) {
            onClose();
          }
        }
      }}
    >
      <div className="jm-modal-heading">
        <h2 id={titleId}>{title}</h2>
        <Button variant="icon" aria-label={"Close " + title.toLowerCase()} onClick={onClose}>
          <X aria-hidden="true" />
        </Button>
      </div>
      {children}
    </dialog>
  );
}
