import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CsvImport } from "./CsvImport";

const PREVIEW = {
  id: "job1",
  created_at: "2026-11-09T10:00:00Z",
  created_by_name: "Demo Administration",
  file_sha256: "a".repeat(64),
  size_bytes: 2048,
  encoding: "utf-8",
  delimiter: ";",
  date_format: "TT.MM.JJJJ",
  clear_empty: false,
  status: "preview",
  strategy: null,
  preview_counts: { new: 1, changed: 1, unchanged: 0, error: 1, duplicates: 0, warnings: 0 },
  result_counts: null,
  executed_at: null,
  purged_at: null,
  column_mapping: { Kundennummer: "customer_number", Bemerkung: "" },
  file_errors: [],
  file_warnings: [],
  rows: [
    {
      line: 2, customer_number: "0815", status: "changed",
      data: { first_name: "Monika", last_name: "Wurst" },
      changes: { last_name: ["Meyer", "Wurst"] }, changed_fields: ["last_name"],
      errors: [], warnings: [],
    },
    {
      line: 3, customer_number: "00816", status: "new",
      data: { first_name: "Peter", last_name: "Schulz", birth_date: "1990-03-14" },
      changes: null, changed_fields: [], errors: [], warnings: [],
    },
    {
      line: 4, customer_number: "0817", status: "error", data: {}, changes: null,
      changed_fields: [], errors: ["Geburtsdatum: ungültiges Datum oder falsches Format."],
      warnings: [],
    },
  ],
};

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => vi.restoreAllMocks());

describe("CsvImport", () => {
  it("zeigt Vorschau mit Änderungen und gibt den Import erst nach Bestätigung frei", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/admin/imports") && init?.method === "POST") return json(PREVIEW, 201);
      if (url.endsWith("/admin/imports")) return json([]);
      if (url.endsWith("/execute")) {
        return json({ ...PREVIEW, status: "executed", result_counts: { new: 1, changed: 1, unchanged: 0, skipped_errors: 1 } });
      }
      return json({}, 404);
    });

    render(<CsvImport />);
    const file = new File(["Kundennummer;Vorname\n"], "stammdaten.csv", { type: "text/csv" });
    fireEvent.change(screen.getByLabelText("CSV-Datei"), { target: { files: [file] } });
    const submit = screen.getByRole("button", { name: "Datei prüfen (Vorschau)" });
    expect(submit).toBeEnabled();
    // jsdom prüft Pflichtfelder bei Klick; das Absenden des Formulars direkt auslösen
    fireEvent.submit(submit.closest("form")!);

    expect(await screen.findByRole("heading", { name: "Vorschau prüfen" })).toBeInTheDocument();
    expect(screen.getByText("Meyer")).toBeInTheDocument(); // alter Wert durchgestrichen
    expect(screen.getByText("00816")).toBeInTheDocument(); // führende Nullen
    expect(screen.getByText(/ungültiges Datum/)).toBeInTheDocument();

    const executeButton = screen.getByRole("button", { name: "Import ausführen" });
    expect(executeButton).toBeDisabled();
    fireEvent.click(screen.getByLabelText("Ich habe die Vorschau geprüft."));
    // Fehlerhafte Zeilen: ohne ausdrückliche Teilimport-Wahl weiterhin gesperrt (CSV-006)
    expect(executeButton).toBeDisabled();
    fireEvent.click(screen.getByLabelText(/Nur fehlerfreie Zeilen importieren/));
    expect(executeButton).toBeEnabled();

    fireEvent.click(executeButton);
    expect(await screen.findByText("Import wurde ausgeführt.")).toBeInTheDocument();
    const call = fetchMock.mock.calls.find(([u]) => String(u).endsWith("/execute"));
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({
      strategy: "valid_only",
      confirm_clear: false,
    });
  });
});
