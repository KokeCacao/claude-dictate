from datetime import datetime

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk, Pango


class HistoryWindow(Gtk.Window):
    def __init__(self, history):
        super().__init__(title="听写历史")
        self.history = history
        self.set_default_size(560, 430)
        self.set_icon_name("audio-input-microphone")
        self.connect("delete-event", lambda window, _event: window.hide_on_delete())
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_border_width(12)
        self.add(box)

        pane = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL)
        pane.set_position(190)
        box.pack_start(pane, True, True, 0)
        self.rows = Gtk.ListStore(str, str, str)
        view = Gtk.TreeView(model=self.rows)
        view.set_search_column(2)
        view.append_column(Gtk.TreeViewColumn("时间", Gtk.CellRendererText(), text=0))
        preview = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END)
        view.append_column(Gtk.TreeViewColumn("转写", preview, text=1))
        self.selection = view.get_selection()
        self.selection.connect("changed", self.selected)
        pane.pack1(self.scroll(view), True, False)

        detail = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR,
                              left_margin=8, right_margin=8, top_margin=8, bottom_margin=8)
        self.buffer = detail.get_buffer()
        pane.pack2(self.scroll(detail), True, False)
        footer = Gtk.Box(spacing=8)
        box.pack_end(footer, False, False, 0)
        self.note = Gtk.Label(xalign=0, wrap=True)
        footer.pack_start(self.note, True, True, 0)
        self.copy_button = Gtk.Button.new_with_label("复制全文")
        self.copy_button.connect("clicked", self.copy)
        footer.pack_end(self.copy_button, False, False, 0)

    @staticmethod
    def scroll(widget):
        scroller = Gtk.ScrolledWindow()
        scroller.set_shadow_type(Gtk.ShadowType.IN)
        scroller.add(widget)
        return scroller

    @staticmethod
    def row(stamp, text):
        date = datetime.fromtimestamp(stamp / 1000).strftime("%Y-%m-%d %H:%M:%S")
        return date, " ".join(text[:160].split()), text

    def open(self):
        self.rows.clear()
        for entry in self.history.entries():
            self.rows.append(self.row(*entry))
        if len(self.rows):
            self.selection.select_path(0)
        else:
            self.selected(self.selection)
        self.show_all()
        self.present()

    def added(self, stamp, text):
        was_empty = not len(self.rows)
        self.rows.prepend(self.row(stamp, text))
        if was_empty:
            self.selection.select_path(0)
        self.note.set_text(self.history.warning)

    def selected(self, selection):
        model, row = selection.get_selected()
        self.buffer.set_text(model[row][2] if row is not None else "")
        self.copy_button.set_sensitive(row is not None)
        self.note.set_text(self.history.warning or ("还没有听写记录" if row is None else ""))

    def copy(self, _):
        model, row = self.selection.get_selected()
        if row is not None:
            clip = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            clip.set_text(model[row][2], -1)
            clip.store()
            self.note.set_text(self.history.warning or "已复制")
