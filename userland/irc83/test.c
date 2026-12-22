#define IRC_TEST
#include "../apps82/irc.c"
#include <assert.h>
static void message(const char *s) {
    char local[513];
    strcpy(local, s);
    assert(incoming(local) == 0);
}
int main(void) {
    char tmp[] = "/tmp/lil-irc.XXXXXX";
    assert(mkdtemp(tmp) && setenv("HOME", tmp, 1) == 0);
    assert(select_server());
    assert(!strcmp(server.host, "irc.example.org") && !strcmp(server.channel, "#retro"));
    load_saved();
    assert(nsaved == 1 && !strcmp(saved[0].channel, "#retro"));
    assert(!room_ok("#x,#y") && !host_ok("bad\rhost") && !nick_ok("bad nick"));
    Favorite f;
    assert(!server.plain && !strcmp(server.port, "6697"));
    assert(endpoint(&f, presets[3]) && f.plain && !strcmp(f.port, "6667"));
    assert(!endpoint(&f, "host:0") && !endpoint(&f, "host:65536") &&
           !endpoint(&f, "irc://host:bad"));
    assert(endpoint(&f, "ircs://host:7000") && !f.plain && !strcmp(f.port, "7000"));
    assert(endpoint(&f, "irc://irc.example.org:6697") && f.plain);
    assert(!strcmp(change_saved(&f, "#retro", -1), "Saved."));
    load_saved();
    assert(nsaved == 2 && saved[1].plain && !strcmp(saved[1].port, "6697"));
    assert(!strcmp(change_saved(NULL, NULL, 1), "Removed."));
    strcpy(account, "test");
    strcpy(password, "secret");
    auth = WAIT_CAP;
    message(":test CAP neo ACK :sasl");
    assert(!strcmp(last_sent, "AUTHENTICATE PLAIN"));
    message("AUTHENTICATE +");
    assert(!strcmp(last_sent, "AUTHENTICATE AHRlc3QAc2VjcmV0") && !*password);
    message(":test 903 neo :Accepted");
    assert(!strcmp(last_sent, "CAP END") && auth == IDENTIFIED);
    auth = WAIT_CAP;
    strcpy(password, "dummy");
    char refused[] = ":test CAP neo NAK :sasl";
    assert(incoming(refused) < 0 && !*password);
    auth = GUEST;
    message(":test 001 neo :Welcome");
    message(":test 005 neo CHANTYPES=# ELIST=CMNTU :supported");
    message(":test 376 neo :End of MOTD");
    assert(listing && !strcmp(last_sent, "LIST >49"));
    message("PING :token");
    assert(!strcmp(last_sent, "PONG :token"));
    for (int i = 0; i < 135; i++) {
        char buf[128];
        snprintf(buf, sizeof buf, ":test 322 neo #c%d %d :A channel", i, i);
        message(buf);
    }
    message(":test 323 neo :End");
    assert(!listing && count == 100 && seen == 135 && rooms[99].users == 35);
    assert(!command("n") && page == 10);
    assert(!command("p") && page == 0);
    assert(!command("1") && !strcmp(last_sent, "JOIN #c134"));
    message(":neo!user@host JOIN :#c134");
    assert(!browsing && !strcmp(room, "#c134"));
    message(":test 353 neo = #c134 :@neo +amy max");
    message(":test 366 neo #c134 :End");
    assert(present == 3 && names_ready && member_index("Amy") >= 0);
    message(":test 332 neo #c134 :Test topic");
    assert(!strcmp(topic, "Test topic"));
    int ends[2];
    char out[411];
    assert(!pipe(ends));
    assert(write(ends[1], "half line\n", 10) == 10);
    close(ends[1]);
    assert(dup2(ends[0], 0) == 0);
    close(ends[0]);
    full_screen = true;
    for (int i = 0; i < 9; i++)
        assert(edit_key(out) == 0);
    message(":amy!a@b PRIVMSG #c134 :Hi there");
    chat_draw();
    full_screen = false;
    assert(!strcmp(draft, "half line") && edit_key(out) == 1 && !strcmp(out, "half line"));
    assert(strstr(history[used_rows - 1].text, "<amy> Hi there"));
    message(":max!m@h PART #c134 :Gone");
    message(":bob!a@b JOIN #c134");
    message(":bob!a@b NICK :robert");
    assert(present == 3 && member_index("robert") >= 0);
    message(":robert!a@b QUIT :gone");
    assert(present == 2);
    update_view();

    (void)stop_chat;
    assert(!command("hello") && !strcmp(last_sent, "PRIVMSG #c134 :hello"));
    assert(!command("/save"));
    load_saved();
    assert(nsaved == 2 && !strcmp(saved[1].channel, room));
    assert(!command("/find FPGA") && !strcmp(last_sent, "LIST"));
    message(":test 322 neo #os 7 :Linux on fpga");
    message(":test 322 neo #other 12 :Text");
    message(":test 323 neo :End");
    assert(count == 1 && !strcmp(rooms[0].name, "#os"));
    assert(!command("f") && !strcmp(last_sent, "JOIN #retro"));
    message(":test 473 neo #retro :Invite only");
    assert(!*joining && browsing);
    assert(!command("##chat"));
    message(":test 477 neo ##chat :You need to be identified");
    assert(!*joining && browsing);
    assert(!command("#other") && !strcmp(last_sent, "JOIN #other"));
    message(":neo!user@host JOIN #other");
    assert(!strcmp(last_sent, "PART #c134") && !strcmp(room, "#other"));
    assert(!command("/channels") && browsing);
    assert(!command("/back") && !browsing);
    assert(!command("/channels"));
    can_filter = false;
    assert(!command("/list") && !strcmp(last_sent, "LIST"));
    message(":test 263 neo LIST :Slow down");
    assert(!listing && !count);
    assert(!command("#c++") && !strcmp(last_sent, "JOIN #c++"));
    assert(!command("/cancel") && !*joining);
    assert(!command("/back") && !browsing && !strcmp(room, "#other"));
    assert(command("/quit") == 1);
    assert(!strcmp(change_saved(NULL, NULL, 0), "Removed."));
    load_saved();
    assert(nsaved == 1 && !strcmp(saved[0].channel, "#c134"));
    unlink(favorites_path());
    rmdir(tmp);
    puts("Favorites, busy list, pages, search, joins, failed switch, PING, chat and quit passed");
}
