"use client";

// The toast (design Ledger v4): bottom right, once per completed action, gone after 4 s. A screen
// calls showToast after its data hook reported the action done; the toast only displays the
// sentence. The store lives in this module so a toast survives a page change inside the shell.
import { useEffect, useSyncExternalStore } from "react";

const SHOW_MS = 4000;

let current: { id: number; text: string } | null = null;
let nextId = 1;
const listeners = new Set<() => void>();

function emit() {
  listeners.forEach((listener) => listener());
}

/** Shows one sentence, for example "Release submitted". */
export function showToast(text: string): void {
  current = { id: nextId++, text };
  emit();
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function Toaster() {
  const toast = useSyncExternalStore(
    subscribe,
    () => current,
    () => null,
  );
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => {
      if (current?.id === toast.id) {
        current = null;
        emit();
      }
    }, SHOW_MS);
    return () => clearTimeout(timer);
  }, [toast]);
  return (
    <div aria-live="polite" className="fixed right-6 bottom-6 z-30">
      {toast ? (
        <p
          key={toast.id}
          className="op-rise flex items-center gap-2.5 rounded-[10px] bg-ink px-4 py-3 text-sm leading-5 text-white shadow-pop"
          data-testid="toast"
        >
          <svg viewBox="0 0 12 12" width="14" height="14" aria-hidden="true" focusable="false">
            <path
              d="M2.5 6.2l2.3 2.3 4.7-5"
              fill="none"
              stroke="#fff"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          {toast.text}
        </p>
      ) : null}
    </div>
  );
}
