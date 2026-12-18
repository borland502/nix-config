# Inspect the service menu with KIO

Do not debug a context menu by right-clicking and guessing. Build this once and bisect a `.desktop`
file in seconds. It prints the exact action list Dolphin would show for a given path.

`probe.cpp`:

```cpp
#include <QApplication>
#include <QMenu>
#include <QAction>
#include <QUrl>
#include <cstdio>
#include <functional>
#include <KFileItem>
#include <KFileItemListProperties>
#include <KFileItemActions>

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    if (argc < 2) { fprintf(stderr, "usage: probe <file>\n"); return 2; }
    KFileItem item(QUrl::fromLocalFile(QString::fromLocal8Bit(argv[1])));
    item.determineMimeType();
    printf("mimetype: %s\n", item.mimetype().toUtf8().constData());
    KFileItemList l; l << item;
    KFileItemActions acts;
    acts.setItemListProperties(KFileItemListProperties(l));
    QMenu menu;
    acts.addActionsTo(&menu);
    std::function<void(QMenu *, QString)> dump = [&](QMenu *m, QString ind) {
        for (QAction *a : m->actions()) {
            if (a->isSeparator()) continue;
            printf("%s\n", (ind + "- " + a->text()).toUtf8().constData());
            if (a->menu()) dump(a->menu(), ind + "    ");
        }
    };
    dump(&menu, QString());
    return 0;
}
```

Build and run it **outside any nix shell** — nix's `ld` cannot link the distro Qt/KF6 libraries and
produces a wall of bogus undefined references:

```bash
cat > build.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
INC=()
while IFS= read -r d; do INC+=("-I$d"); done < <(find /usr/include/KF6 -maxdepth 1 -type d)
INC+=(-I/usr/include/qt6 -I/usr/include/qt6/QtCore -I/usr/include/qt6/QtGui
      -I/usr/include/qt6/QtWidgets -I/usr/lib/qt6/mkspecs/linux-g++)
/usr/bin/g++ -std=c++20 -fPIC probe.cpp -o probe "${INC[@]}" \
  -lQt6Core -lQt6Gui -lQt6Widgets -lKF6KIOWidgets -lKF6KIOCore -lKF6Service
EOF
env -i HOME="$HOME" PATH=/usr/local/bin:/usr/bin:/bin bash build.sh

env -i HOME="$HOME" PATH=/usr/bin:/bin XDG_DATA_HOME="$HOME/.local/share" \
  XDG_DATA_DIRS=/usr/local/share:/usr/share QT_QPA_PLATFORM=offscreen \
  ./probe /path/to/some/file.exe
```

Three build details that each cost a round trip:

- **All** of `/usr/include/KF6/*` must be on the include path (`kio_version.h` lives in `KF6/KIO`,
  not `KF6/KIOCore`), plus `/usr/lib/qt6/mkspecs/linux-g++` for `qplatformdefs.h`.
- `QT_QPA_PLATFORM=offscreen` — otherwise it needs a display.
- Print with `printf`, not `qInfo()`. Qt filters `qInfo` by default and the probe appears to run
  silently and succeed.

To bisect, write candidate `.desktop` bodies to the deployed path in a loop and grep the probe's
output for your action name. Restore the original when done.
