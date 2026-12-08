"use client";

// The file field of the upload form as a drop zone (design Ledger v4): a real file input inside a
// dashed card, with the chosen file's name. It only reports the file chosen.

export function FileDrop({
  file,
  onFile,
}: {
  file: File | null;
  onFile: (file: File | null) => void;
}) {
  return (
    <label className="flex cursor-pointer items-center gap-4 rounded-xl border border-dashed border-line-strong bg-row-hover px-6 py-5 transition-colors duration-150 focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-accent hover:border-[#aba598] hover:bg-subtle">
      <svg
        viewBox="0 0 20 20"
        width="20"
        height="20"
        aria-hidden="true"
        focusable="false"
        fill="none"
      >
        <path
          d="M10 13V3m0 0L6 7m4-4l4 4M3 13v3a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-3"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <span className="flex min-w-0 flex-col gap-1">
        <span className="text-[15px] leading-6 font-semibold">Choose a CSV file</span>
        <span className="truncate font-mono text-[13px] leading-[18px] text-ink-2">
          {file ? file.name : "Tape file (CSV)"}
        </span>
      </span>
      <input
        type="file"
        name="file"
        required
        accept=".csv,text/csv"
        className="sr-only"
        data-testid="upload-file"
        onChange={(event) => onFile(event.currentTarget.files?.[0] ?? null)}
      />
    </label>
  );
}
