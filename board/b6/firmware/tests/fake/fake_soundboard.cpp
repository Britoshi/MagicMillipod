// A model of the Adafruit Audio FX sound board (product 2217) as Adafruit
// describe it (b6/design/FACTS.md section 4), joined to the Mega's Serial1 and
// to its control lines. What Adafruit do not state is a setting in sfx::cfg.
//
//   RST low: the board stops. RST let go: it starts again after cfg.boot_us,
//   in serial (UART) mode if UG is LOW at that moment, else in pins (GPIO) mode,
//   at volume cfg.power_up_level, and prints its start-up lines (one of them
//   "Adafruit FX Sound Board 9/10/14").
//   Serial mode: "+" / "-" + line end -> volume +-2 (0..204), answered "00ddd".
//   "#N" -> plays track N (ACT low until it ends, then "done"). While a track
//   plays: "=" pause, ">" resume, "q" stop act at once (one character); "#N" is
//   ignored unless cfg.hash_while_playing; "+" / "-" work if cfg.vol_while_playing.
//   Pins mode: T0..T2 pulled low -> that track; Vol+ / Vol- pulled low -> +-cfg.gpio_step.
#include "Arduino.h"
#include "FakeHost.h"

#include <algorithm>
#include <cstdio>
#include <cstdlib>

namespace fake {
namespace sfx {

static const uint64_t BYTE_US = 1042;     // 10 bits at 9600 baud

Config cfg;
std::vector<Event> log;
Mode     mode = BOOTING;
int      level = 204;
int      playing = -1;
bool     paused = false;
int      cap = 204;
uint64_t cap_violations = 0;
std::string cap_first;
uint64_t track_before_volume = 0;
uint64_t rx_overflow = 0;
uint64_t bytes_to_board = 0;
bool     uart_begun = false;
unsigned long baud = 0;

static uint64_t g_boot_at = UINT64_MAX;     // start-up over at this time (while BOOTING)
static bool     g_uart_at_boot = false;
static uint64_t g_track_end = UINT64_MAX;
static uint64_t g_paused_left = 0;
static int      g_vol_cmds = 0;              // volume commands since the last start-up
static bool     g_cap_armed = false;         // the level has been at or under the cap since the last start-up
static uint64_t g_replies = 0;
static std::string g_line;
static std::string g_sent;                   // everything the Mega sent

static std::deque<std::pair<uint64_t, uint8_t>> g_to_board;     // bytes on the Mega's TX line, with arrival time
static std::deque<std::pair<uint64_t, uint8_t>> g_to_mega;      // bytes on the board's TX line
static uint64_t g_mega_line_free = 0, g_board_line_free = 0;
static std::deque<uint8_t> g_rx;                                // the Mega's receive buffer (63 bytes)

static int line_state[34];                   // last seen: 1 = pulled low

static void ev(EvType t, int a = 0, int b = 0, const std::string &text = "")
{
    log.push_back(Event{now_us, t, a, b, text});
}

static void level_changed()
{
    if (level <= cap) g_cap_armed = true;
    else if (g_cap_armed && cap_violations++ == 0) {
        char b[120];
        snprintf(b, sizeof b, "the volume went up to %d (cap %d) at %.4f s", level, cap, now_us / 1e6);
        cap_first = b;
    }
    if (level > cap && playing >= 0 && cap_violations++ == 0) {
        char b[120];
        snprintf(b, sizeof b, "a track played at volume %d (cap %d) at %.4f s", level, cap, now_us / 1e6);
        cap_first = b;
    }
}

static void emit(const std::string &s)
{
    if (cfg.tx_dead) return;
    uint64_t t = std::max(now_us + cfg.reply_delay_us, g_board_line_free);
    for (char c : s) {
        t += BYTE_US;
        g_to_mega.push_back({t, (uint8_t)c});
    }
    g_board_line_free = t;
}

static void start_track(int n)
{
    if (g_vol_cmds == 0) track_before_volume++;
    playing = n;
    paused = false;
    g_track_end = now_us + cfg.track_us[n];
    ev(EV_TRACK, n, level);
    if (level > cap && cap_violations++ == 0) {
        char b[120];
        snprintf(b, sizeof b, "track %d started at volume %d (cap %d) at %.4f s", n, level, cap, now_us / 1e6);
        cap_first = b;
    }
}

static void stop_track()
{
    playing = -1;
    paused = false;
    g_track_end = UINT64_MAX;
}

static void change_volume(int dir, char how)
{
    level = std::max(0, std::min(204, level + dir));
    g_vol_cmds++;
    ev(EV_VOL, level, how);
    level_changed();
}

static void process_line(const std::string &l)
{
    ev(EV_LINE, 0, 0, l);
    if (l == "+" || l == "-") {
        if (playing >= 0 && !(paused ? cfg.vol_while_paused : cfg.vol_while_playing)) {
            ev(EV_IGNORED, 0, 0, l + (paused ? " (paused)" : " (playing)"));
            return;
        }
        change_volume(l == "+" ? 2 : -2, l[0]);
        g_replies++;
        char b[16];
        if (cfg.garble == 1 || (cfg.garble == 2 && g_replies % 2 == 0)) snprintf(b, sizeof b, "0%c1%c%d", '?', 'x', level % 10);
        else                                                           snprintf(b, sizeof b, "%05d", level);
        emit(std::string(b) + cfg.eol);
        return;
    }
    if (!l.empty() && l[0] == '#') {
        bool digits = l.size() > 1;
        for (size_t i = 1; i < l.size(); i++) if (l[i] < '0' || l[i] > '9') digits = false;
        if (!digits) { ev(EV_IGNORED, 0, 0, l); return; }
        int n = atoi(l.c_str() + 1);
        if (playing >= 0 && !cfg.hash_while_playing) { ev(EV_IGNORED, 0, 0, l + " (playing)"); return; }
        if (n > 2) { emit("NoFile" + cfg.eol); ev(EV_IGNORED, 0, 0, l + " (no such file)"); return; }
        start_track(n);
        emit("play\t" + std::to_string(n) + cfg.eol);
        return;
    }
    ev(EV_IGNORED, 0, 0, l);
}

static void board_rx(uint8_t c)
{
    bytes_to_board++;
    if (mode != UART) return;                 // resetting, starting, or in pins mode: not listening
    if (playing >= 0) {
        if (c == '=') { if (!paused) { paused = true; g_paused_left = g_track_end - now_us; g_track_end = UINT64_MAX; ev(EV_PAUSE, playing); } emit("="); return; }
        if (c == '>') { if (paused) { paused = false; g_track_end = now_us + g_paused_left; ev(EV_RESUME, playing); } emit(">"); return; }
        if (c == 'q') { ev(EV_STOP, playing); stop_track(); emit("q" + cfg.eol); return; }
    } else if (c == '=' || c == '>' || c == 'q') {
        ev(EV_IGNORED, 0, 0, std::string(1, (char)c));
        return;
    }
    if (c == '\r') return;
    if (c != '\n') {
        g_line += (char)c;
        if (g_line.size() > 40) g_line.clear();
        return;
    }
    std::string l = g_line;
    g_line.clear();
    process_line(l);
}

void power_on()
{
    for (int p = 27; p <= 33; p++) line_state[p] = line_low((uint8_t)p);
    mode = BOOTING;
    g_uart_at_boot = line_low(28);
    g_boot_at = now_us + cfg.boot_us;
}

bool act_low() { return (mode == UART || mode == GPIO) && playing >= 0; }

void on_line_change(uint8_t pin)
{
    int low = line_low(pin);
    if (line_state[pin] == low) return;
    line_state[pin] = low;
    if (pin == 27) {                          // RST
        if (low) {
            mode = RESET;
            stop_track();
            g_to_mega.clear();                // whatever it was sending stops
            g_board_line_free = 0;
            g_line.clear();
            ev(EV_RESET);
        } else {
            mode = BOOTING;
            g_uart_at_boot = line_low(28);    // UG at the moment it starts
            g_boot_at = now_us + cfg.boot_us;
        }
        return;
    }
    if (mode != GPIO || !low) return;         // the other lines only act in pins mode, on being pulled low
    if (pin >= 31 && pin <= 33) start_track(pin - 31);
    else if (pin == 29) change_volume(cfg.gpio_step, 'u');
    else if (pin == 30) change_volume(-cfg.gpio_step, 'd');
}

uint64_t next_event_us()
{
    uint64_t t = UINT64_MAX;
    if (!g_to_board.empty()) t = std::min(t, g_to_board.front().first);
    if (!g_to_mega.empty())  t = std::min(t, g_to_mega.front().first);
    if (mode == BOOTING)     t = std::min(t, g_boot_at);
    if (playing >= 0 && !paused && (mode == UART || mode == GPIO)) t = std::min(t, g_track_end);
    return t;
}

void run_event()
{
    if (!g_to_board.empty() && g_to_board.front().first <= now_us) {
        uint8_t c = g_to_board.front().second;
        g_to_board.pop_front();
        board_rx(c);
        return;
    }
    if (!g_to_mega.empty() && g_to_mega.front().first <= now_us) {
        uint8_t c = g_to_mega.front().second;
        g_to_mega.pop_front();
        if (!uart_begun) return;
        if (g_rx.size() >= 63) rx_overflow++;
        else g_rx.push_back(c);
        return;
    }
    if (mode == BOOTING && g_boot_at <= now_us) {
        mode = g_uart_at_boot ? UART : GPIO;
        level = cfg.power_up_level;
        g_vol_cmds = 0;
        g_cap_armed = false;
        level_changed();
        g_boot_at = UINT64_MAX;
        ev(EV_BOOT, mode);
        emit("\r\n");
        emit("Adafruit FX Sound Board 9/10/14" + cfg.eol);
        emit("FAT type: FAT16" + cfg.eol);
        emit("Files: 3" + cfg.eol);
        return;
    }
    if (playing >= 0 && !paused && g_track_end <= now_us) {
        int n = playing;
        stop_track();
        ev(EV_TRACK_END, n);
        if (mode == UART) emit("done" + cfg.eol);
        return;
    }
    fprintf(stderr, "FAKE ERROR: sound board event with nothing due\n");
    exit(3);
}

void mega_tx(uint8_t c)
{
    if (!uart_begun) return;
    g_sent += (char)c;
    // the 64-byte transmit buffer is full: wait for room, as HardwareSerial::write() does
    size_t in_flight = 0;
    for (auto &b : g_to_board) if (b.first > now_us) in_flight++;
    if (in_flight >= 64) advance(g_to_board.front().first - now_us);
    uint64_t t = std::max(now_us, g_mega_line_free) + BYTE_US;
    g_mega_line_free = t;
    g_to_board.push_back({t, c});
}

int mega_rx_available() { return (int)g_rx.size(); }
int mega_rx_peek()      { return g_rx.empty() ? -1 : g_rx.front(); }
int mega_rx_read()
{
    if (g_rx.empty()) return -1;
    int c = g_rx.front();
    g_rx.pop_front();
    return c;
}
void mega_flush()
{
    if (g_mega_line_free > now_us) advance(g_mega_line_free - now_us);
}

int count(EvType t, uint64_t from_us, uint64_t to_us)
{
    int n = 0;
    for (const Event &e : log)
        if (e.type == t && e.t_us >= from_us && e.t_us < to_us) n++;
    return n;
}

std::string text_sent() { return g_sent; }

} // namespace sfx
} // namespace fake
