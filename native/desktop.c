/* X11 push-to-talk and paste. Only the three dictation actions leave this file. */
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <X11/XKBlib.h>
#include <X11/keysym.h>
#include <X11/extensions/XInput2.h>
#include <X11/extensions/XRes.h>
#include <X11/extensions/XTest.h>
#include <glib-unix.h>
#include <stdint.h>
#include <string.h>

static Display *display;
static Window root;
static int xi_opcode, control, escape_key;
static guint source_id, timer_id;
static gboolean enabled, down, speaking, escape_grabbed;
static Time control_pressed_at;
/* Start capture early. Only a deliberate hold may paste on release. */
enum { MIC_START_DELAY_MS = 60, MIN_DICTATION_HOLD_MS = 220 };
static void (*notify_key)(int);
static int (*old_error)(Display *, XErrorEvent *);
static XResClient paste_client;
static pid_t paste_pid;
static gboolean have_paste_client, have_client_pids;
static Time next_input;
static unsigned int paste_modifiers;

static int handle_x_error(Display *d, XErrorEvent *error) {
    /* Focused windows can disappear, and another application may own Escape. */
    if (d == display && (error->error_code == BadWindow || error->error_code == BadAccess))
        return 0;
    return old_error ? old_error(d, error) : 0;
}

void cd_escape(int grab) {
    if (!display || !!grab == escape_grabbed) return;
    escape_grabbed = !!grab;
    if (grab)
        XGrabKey(display, escape_key, AnyModifier, root, False, GrabModeAsync, GrabModeAsync);
    else
        XUngrabKey(display, escape_key, AnyModifier, root);
    XFlush(display);
}

static void clear_timer(void) {
    if (timer_id) g_source_remove(timer_id);
    timer_id = 0;
}

static gboolean start_hold(gpointer unused) {
    (void)unused;
    timer_id = 0;
    if (down && enabled) {
        speaking = TRUE;
        notify_key(1);
    }
    return G_SOURCE_REMOVE;
}

static gboolean other_key_down(void) {
    char keys[32];
    XQueryKeymap(display, keys);
    keys[control >> 3] &= ~(1 << (control & 7));
    for (size_t i = 0; i < sizeof(keys); i++)
        if (keys[i]) return TRUE;
    return FALSE;
}

static void raw_key(int key, gboolean pressed, Time timestamp) {
    if (!enabled) return;
    if (key == escape_key && pressed && escape_grabbed) {
        clear_timer();
        speaking = FALSE;
        notify_key(3);
    } else if (key == control) {
        if (pressed && !down) {
            down = TRUE;
            control_pressed_at = timestamp;
            if (!other_key_down())
                timer_id = g_timeout_add(MIC_START_DELAY_MS, start_hold, NULL);
        } else if (!pressed && down) {
            clear_timer();
            down = FALSE;
            if (speaking) {
                speaking = FALSE;
                guint32 held_ms = (guint32)(timestamp - control_pressed_at);
                notify_key(held_ms >= MIN_DICTATION_HOLD_MS ? 2 : 3);
            }
        }
    } else if (pressed && down) {
        /* Let all normal Ctrl combinations reach their original application. */
        clear_timer();
        if (speaking) {
            speaking = FALSE;
            notify_key(3);
        }
    }
}

static void observe_paste_input(XIRawEvent *event) {
    if (!have_paste_client || next_input) return;
    if (event->evtype == XI_RawButtonPress) {
        next_input = event->time;
        return;
    }
    if (event->evtype != XI_RawKeyPress && event->evtype != XI_RawKeyRelease) return;
    KeySym key = XkbKeycodeToKeysym(display, event->detail, 0, 0);
    unsigned int bit = 0;
    switch (key) {
    case XK_Control_L: bit = 1; break;
    case XK_Control_R: bit = 2; break;
    case XK_Shift_L:   bit = 4; break;
    case XK_Shift_R:   bit = 8; break;
    }
    if (event->evtype == XI_RawKeyRelease) {
        paste_modifiers &= ~bit;
    } else {
        paste_modifiers |= bit;
        if ((key == XK_v && (paste_modifiers & 3)) || key == XK_Menu ||
            ((key == XK_Insert || key == XK_F10) && (paste_modifiers & 12)))
            next_input = event->time;
    }
}

static gboolean read_events(gint fd, GIOCondition condition, gpointer unused) {
    (void)fd; (void)unused;
    if (condition & (G_IO_ERR | G_IO_HUP)) return G_SOURCE_REMOVE;
    while (XPending(display)) {
        XEvent e;
        XNextEvent(display, &e);
        if (e.type == GenericEvent && e.xcookie.extension == xi_opcode &&
            XGetEventData(display, &e.xcookie)) {
            observe_paste_input(e.xcookie.data);
            if (e.xcookie.evtype == XI_RawKeyPress || e.xcookie.evtype == XI_RawKeyRelease) {
                XIRawEvent *key = e.xcookie.data;
                raw_key(key->detail, e.xcookie.evtype == XI_RawKeyPress, key->time);
            }
            XFreeEventData(display, &e.xcookie);
        }
    }
    return G_SOURCE_CONTINUE;
}

int cd_open(void (*callback)(int)) {
    display = XOpenDisplay(NULL);
    if (!display) return 0;
    int event, error, major = 2, minor = 0;
    if (!XQueryExtension(display, "XInputExtension", &xi_opcode, &event, &error) ||
        XIQueryVersion(display, &major, &minor) != Success ||
        !XTestQueryExtension(display, &event, &error, &major, &minor)) return 0;
    old_error = XSetErrorHandler(handle_x_error);
    root = DefaultRootWindow(display);
    control = XKeysymToKeycode(display, XK_Control_R);
    escape_key = XKeysymToKeycode(display, XK_Escape);
    if (!control || !escape_key) return 0;
    notify_key = callback;
    int res_major, res_minor;
    have_client_pids = XResQueryVersion(display, &res_major, &res_minor) &&
                       (res_major > 1 || (res_major == 1 && res_minor >= 2));
    unsigned char mask[XIMaskLen(XI_RawButtonPress)] = {0};
    XISetMask(mask, XI_RawKeyPress);
    XISetMask(mask, XI_RawKeyRelease);
    XISetMask(mask, XI_RawButtonPress);
    XIEventMask events = { XIAllMasterDevices, sizeof(mask), mask };
    XISelectEvents(display, root, &events, 1);
    XSync(display, False);
    source_id = g_unix_fd_add(ConnectionNumber(display), G_IO_IN | G_IO_ERR | G_IO_HUP,
                              read_events, NULL);
    return 1;
}

void cd_enabled(int state) {
    enabled = !!state;
    if (!enabled) {
        clear_timer();
        cd_escape(0);
        speaking = down = FALSE;
    }
}

unsigned long cd_clip_owner(void) {
    return XGetSelectionOwner(display, XInternAtom(display, "CLIPBOARD", False));
}

static gboolean terminal_class(const char *name) {
    static const char *const terminals[] = {
        "gnome-terminal", "org.gnome.terminal", "kgx", "org.gnome.console", "ptyxis",
        "org.gnome.ptyxis", "konsole", "org.kde.konsole", "tilix", "terminator",
        "xfce4-terminal", "mate-terminal", "qterminal", "lxterminal", "terminal",
        "kitty", "alacritty", "wezterm", "org.wezfurlong.wezterm", "guake",
        "yakuake", "xterm", "urxvt", "rxvt", "ghostty", "com.mitchellh.ghostty",
        "foot", "x-terminal-emulator", NULL
    };
    if (!name) return FALSE;
    for (int i = 0; terminals[i]; i++)
        if (!g_ascii_strcasecmp(name, terminals[i])) return TRUE;
    return !g_ascii_strcasecmp(name, "gnome-terminal-server");
}

static gboolean terminal_at(Window w) {
    while (w != None && w != root && w != PointerRoot) {
        XClassHint cls = {0};
        if (XGetClassHint(display, w, &cls)) {
            gboolean terminal = terminal_class(cls.res_name) || terminal_class(cls.res_class);
            if (cls.res_name) XFree(cls.res_name);
            if (cls.res_class) XFree(cls.res_class);
            if (terminal) return TRUE;
        }
        Window r, parent, *children = NULL;
        unsigned int count;
        if (!XQueryTree(display, w, &r, &parent, &children, &count)) break;
        if (children) XFree(children);
        if (parent == w) break;
        w = parent;
    }
    return FALSE;
}

static pid_t client_pid(Window w) {
    if (!have_client_pids) return -1;
    XResClientIdSpec spec = {w, XRES_CLIENT_ID_PID_MASK};
    XResClientIdValue *ids = NULL;
    long count = 0;
    pid_t pid = -1;
    XResQueryClientIds(display, 1, &spec, &count, &ids);
    if (count) pid = XResGetClientPid(ids);
    if (ids) XResClientIdsDestroy(count, ids);
    return pid;
}

static gboolean find_paste_client(Window focus) {
    XResClient *clients = NULL;
    int count = 0;
    gboolean found = FALSE;
    if (XResQueryClients(display, &count, &clients)) {
        for (int i = 0; i < count; i++) {
            if ((focus & ~clients[i].resource_mask) == clients[i].resource_base) {
                paste_client = clients[i];
                found = TRUE;
                break;
            }
        }
        XFree(clients);
    }
    if (found) paste_pid = client_pid(focus);
    return found;
}

/* A selection request usually comes from a hidden window of the destination.
 * Return 1 for the destination, 0 for another reader, -1 for a subsequent
 * paste gesture. Ordinary typing can overlap an application's delayed read. */
int cd_paste_requestor(Window requestor, guint32 timestamp) {
    if (!display || !have_paste_client) return 0;
    read_events(-1, 0, NULL);
    if (next_input && (!timestamp || (int32_t)(timestamp - (uint32_t)next_input) >= 0)) return -1;
    if ((requestor & ~paste_client.resource_mask) == paste_client.resource_base) return 1;
    return paste_pid > 0 && client_pid(requestor) == paste_pid;
}

/* 0 = wait for modifiers, -1 = no destination, -2 = selection changed, 1 = sent. */
int cd_paste(Window owner) {
    Window focus, r, child;
    int revert, rx, ry, wx, wy;
    unsigned int mask = 0;
    XGetInputFocus(display, &focus, &revert);
    if (focus == None || focus == PointerRoot || focus == root) return -1;
    XQueryPointer(display, root, &r, &child, &rx, &ry, &wx, &wy, &mask);
    if (mask & (ShiftMask | ControlMask | Mod1Mask | Mod3Mask | Mod4Mask | Mod5Mask)) return 0;
    have_paste_client = FALSE;
    if (!find_paste_client(focus)) return -1;
    gboolean terminal = terminal_at(focus);
    KeyCode ctrl = XKeysymToKeycode(display, XK_Control_L);
    KeyCode shift = XKeysymToKeycode(display, XK_Shift_L);
    KeyCode v = XKeysymToKeycode(display, XK_v);
    XGrabServer(display);
    Window current;
    XGetInputFocus(display, &current, &revert);
    int result = 1;
    if (cd_clip_owner() != owner) result = -2;
    else if (current != focus) result = 0;
    if (result != 1) {
        XUngrabServer(display);
        XFlush(display);
        return result;
    }
    XTestFakeKeyEvent(display, ctrl, True, 0);
    if (terminal) XTestFakeKeyEvent(display, shift, True, 0);
    XTestFakeKeyEvent(display, v, True, 0);
    XTestFakeKeyEvent(display, v, False, 0);
    if (terminal) XTestFakeKeyEvent(display, shift, False, 0);
    XTestFakeKeyEvent(display, ctrl, False, 0);
    XUngrabServer(display);
    XSync(display, False);
    /* Drain our own XTest events before watching for the user's next gesture. */
    read_events(-1, 0, NULL);
    paste_modifiers = 0;
    next_input = CurrentTime;
    have_paste_client = TRUE;
    return 1;
}

void cd_close(void) {
    have_paste_client = FALSE;
    cd_enabled(0);
    if (source_id) g_source_remove(source_id);
    if (display) {
        XSync(display, False);
        XSetErrorHandler(old_error);
        XCloseDisplay(display);
    }
    source_id = 0;
    display = NULL;
}
