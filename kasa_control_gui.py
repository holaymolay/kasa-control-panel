#!/usr/bin/env python3
"""Tkinter GUI for discovering and toggling Kasa smart devices."""

from __future__ import annotations

import asyncio
import errno
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Dict, List

try:
    from kasa import Discover
    from kasa.exceptions import KasaException
except ModuleNotFoundError as exc:  # pragma: no cover - friendly error when deps missing
    raise SystemExit(
        "python-kasa is not installed. Run 'pip install -r requirements.txt' first."
    ) from exc


DeviceRecord = Dict[str, str | bool]


class KasaControlApp:
    """GUI application that discovers and toggles Kasa devices."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Kasa Control Panel")
        self.devices: Dict[str, DeviceRecord] = {}
        self.status_var = tk.StringVar(value="Press Refresh to discover devices")

        self._build_layout()
        self._set_buttons_state("disabled")

    def _build_layout(self) -> None:
        toolbar = ttk.Frame(self.root, padding=10)
        toolbar.pack(fill=tk.X)

        refresh_btn = ttk.Button(toolbar, text="Refresh", command=self.refresh_devices)
        refresh_btn.pack(side=tk.LEFT)

        status_label = ttk.Label(toolbar, textvariable=self.status_var)
        status_label.pack(side=tk.LEFT, padx=10)

        columns = ("alias", "model", "host", "state")
        self.tree = ttk.Treeview(
            self.root,
            columns=columns,
            show="headings",
            height=12,
        )
        for col in columns:
            self.tree.heading(col, text=col.title())
            self.tree.column(col, width=170 if col != "state" else 80, anchor=tk.W)
        self.tree.bind("<<TreeviewSelect>>", lambda evt: self._set_buttons_state())
        self.tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        btn_frame = ttk.Frame(self.root, padding=(10, 0, 10, 10))
        btn_frame.pack(fill=tk.X)

        self.on_btn = ttk.Button(btn_frame, text="Turn On", command=self.turn_on)
        self.on_btn.pack(side=tk.LEFT, padx=5)

        self.off_btn = ttk.Button(btn_frame, text="Turn Off", command=self.turn_off)
        self.off_btn.pack(side=tk.LEFT, padx=5)

        self.toggle_btn = ttk.Button(btn_frame, text="Toggle", command=self.toggle)
        self.toggle_btn.pack(side=tk.LEFT, padx=5)

    def refresh_devices(self) -> None:
        self.status_var.set("Discovering devices...")
        self._set_buttons_state("disabled")
        threading.Thread(target=self._discover_worker, daemon=True).start()

    def _discover_worker(self) -> None:
        try:
            records = asyncio.run(self._discover_devices())
        except OSError as err:
            if err.errno == errno.EPERM:
                self._report_error(
                    "Discovery requires elevated privileges on Linux.\n"
                    "Run with sudo or grant CAP_NET_RAW to python."
                )
                return
            self._report_error(str(err))
            return
        except KasaException as exc:
            self._report_error(f"Discovery failed: {exc}")
            return

        self.root.after(0, lambda: self._populate_tree(records))

    async def _discover_devices(self) -> List[DeviceRecord]:
        devices = await Discover.discover()
        records: List[DeviceRecord] = []
        for host, device in devices.items():
            await device.update()
            records.append(
                {
                    "host": host,
                    "alias": device.alias or "(unknown)",
                    "model": device.model,
                    "state": bool(getattr(device, "is_on", False)),
                }
            )
        return sorted(records, key=lambda rec: rec["alias"])

    def _populate_tree(self, records: List[DeviceRecord]) -> None:
        self.devices = {rec["host"]: rec for rec in records}
        for item in self.tree.get_children():
            self.tree.delete(item)
        for rec in records:
            state_label = "On" if rec["state"] else "Off"
            self.tree.insert(
                "",
                tk.END,
                iid=rec["host"],
                values=(rec["alias"], rec["model"], rec["host"], state_label),
            )
        self.status_var.set(
            f"Discovered {len(records)} device{'s' if len(records) != 1 else ''}."
        )
        self._set_buttons_state()

    def turn_on(self) -> None:
        self._control_selected_device("on")

    def turn_off(self) -> None:
        self._control_selected_device("off")

    def toggle(self) -> None:
        self._control_selected_device("toggle")

    def _control_selected_device(self, action: str) -> None:
        host = self._selected_host()
        if not host:
            messagebox.showinfo("No device", "Select a device first.")
            return
        alias = self.devices.get(host, {}).get("alias", host)
        self.status_var.set(f"{action.title()} '{alias}'...")
        self._set_buttons_state("disabled")
        threading.Thread(
            target=self._control_worker,
            args=(host, action, alias),
            daemon=True,
        ).start()

    def _control_worker(self, host: str, action: str, alias: str) -> None:
        try:
            new_state = asyncio.run(self._perform_action(host, action))
        except OSError as err:
            if err.errno == errno.EPERM:
                self._report_error(
                    "Controlling devices requires elevated privileges if discovery\n"
                    "is needed. Try running with sudo or setcap."
                )
                return
            self._report_error(str(err))
            return
        except KasaException as exc:
            self._report_error(f"Failed to control {alias}: {exc}")
            return

        self.root.after(0, lambda: self._after_action(host, alias, new_state))

    async def _perform_action(self, host: str, action: str) -> bool:
        device = await Discover.discover_single(host)
        if not device:
            raise KasaException(f"Device at {host} not found")
        if action == "toggle":
            await device.update()
            is_on = bool(getattr(device, "is_on", False))
            if is_on:
                await device.turn_off()
            else:
                await device.turn_on()
        elif action == "on":
            await device.turn_on()
        elif action == "off":
            await device.turn_off()
        else:  # pragma: no cover - guarded by button wiring
            raise ValueError(f"Unknown action {action}")
        await device.update()
        return bool(getattr(device, "is_on", False))

    def _after_action(self, host: str, alias: str, new_state: bool) -> None:
        state_label = "On" if new_state else "Off"
        if host in self.devices:
            self.devices[host]["state"] = new_state
        if host in self.tree.get_children(""):
            self.tree.item(
                host,
                values=(
                    self.devices[host]["alias"],
                    self.devices[host]["model"],
                    host,
                    state_label,
                ),
            )
        self.status_var.set(f"{alias} is now {state_label}.")
        self._set_buttons_state()

    def _report_error(self, message: str) -> None:
        def notify() -> None:
            self.status_var.set("Error")
            messagebox.showerror("Kasa Control Panel", message)
            self._set_buttons_state()

        self.root.after(0, notify)

    def _selected_host(self) -> str | None:
        selection = self.tree.selection()
        return selection[0] if selection else None

    def _set_buttons_state(self, state: str | None = None) -> None:
        if state is None:
            state = tk.NORMAL if self._selected_host() else tk.DISABLED
        for btn in (self.on_btn, self.off_btn, self.toggle_btn):
            btn.config(state=state)


def main() -> None:
    root = tk.Tk()
    app = KasaControlApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
