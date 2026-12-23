"""AppImage entry point and hardware-free packaged application check."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import studio


def smoke_test():
    from unittest.mock import patch

    import hid
    import numpy as np

    from tuning.fitter import fit

    def offline(*args):
        raise RuntimeError("Offline self-test")

    with TemporaryDirectory() as folder:
        studio.DATA = Path(folder)
        studio.operate = offline
        app = studio.QApplication([])
        app.setStyle("Fusion")
        app.setStyleSheet(studio.STYLE)
        window = studio.Studio()
        window.show()
        window.worker.wait()
        app.processEvents()

        def check_footer():
            label = window.version_label
            assert label.isVisible() and label.width() >= label.sizeHint().width()
            assert label.geometry().left() > window.note.geometry().right()
            assert (
                label.geometry().right()
                == window.width() - window.layout().contentsMargins().right() - 1
            )
            assert label.geometry().bottom() >= window.height() - 50

        check_footer()
        assert window.welcome.isVisible() and not window.items
        assert not studio.QPixmap(str(studio.ROOT / "icon.svg")).isNull()
        assert callable(hid.enumerate)
        hz = np.geomspace(20, 20000, 361)
        trace = np.column_stack((hz, 85 + 5 * np.sin(np.log(hz))))
        text, _, _ = fit([trace, trace], shape="V-shaped")
        assert len(studio.parse(text)["bands_left"]) == 10
        window.change(
            {"name": "Demo", "kind": "IEM", "photo": "icon.svg", "text": text}, 0
        )
        app.processEvents()
        # Exercise the packaged indicators with a synthetic DAC readback.
        window.state = {
            "on": True,
            "preview": True,
            "presets": [],
            "signature": studio.signature(window.profile),
        }
        window.populate(0)
        assert "TEMPORARY EQ" in window.status.caption.text()
        assert (
            "Demo" in window.status.full_name and "Original" in window.status.full_name
        )
        assert "✓" in window.tuning_buttons[0].text()
        window.state["on"] = False
        window.populate(0)
        assert "PEQ OFF" in window.status.caption.text()
        assert "✓" not in window.tuning_buttons[0].text()
        window.state = None
        window.populate(0)
        assert "OFFLINE" in window.status.caption.text()
        app.processEvents()
        print("Active EQ indicators passed")
        plot = window.curve
        assert plot.isVisible() and len(plot.values) == 1801
        assert not plot.grab().isNull()
        assert plot.depth.isChecked()
        surface = plot.grab(plot.plot_rect().toRect()).toImage()
        plot.depth.click()
        assert plot.grab(plot.plot_rect().toRect()).toImage() != surface
        plot.depth.click()
        print("3D response display passed")
        demo_tunings = [
            {
                "tuning": shape + "-shaped",
                "text": f"Preamp: -4 dB\nFilter 1: ON PK Fc 800 Hz Gain {gain} dB Q 1",
            }
            for shape, gain in [("W", 3), ("V", -2), ("U", -1)]
        ]
        window.change(dict(window.item, tunings=demo_tunings), 0)
        app.processEvents()
        assert plot.compare.isVisible()
        plot.compare.click()
        plot.grab()
        assert list(plot.curves) == ["Original", "V", "U", "W"]
        assert plot.active_key == "Original" and window.pending_preview is None
        plot.legend["Original"].click()
        plot.legend["U"].click()
        assert not plot.grab().isNull() and plot.visible_keys == ("V", "W")
        assert plot.active_key == "Original" and window.pending_preview is None
        plot.legend["Original"].click()
        plot.legend["U"].click()
        print("Curve visibility passed")
        print("Tuning comparison passed")
        plot.bands.click()
        assert not plot.compare.isChecked()
        plot.expand.click()
        app.processEvents()
        assert not window.scroll.isVisible() and not plot.grab().isNull()
        check_footer()
        print(f"Native footer {window.version_label.text()}")
        assert plot.layers
        plot.expand.click()
        assert not window.scroll.isVisible()
        window.drawer.click()
        assert window.scroll.isVisible()
        print("Filter response rendering and controls passed")
        sample = "Preamp: 0 dB\nFilter 1: ON PK Fc 1000 Hz Gain 5 dB Q 1"
        margin, _, warning = studio.tunings.preamp_check(sample)
        assert (
            margin < 0 and "Outside preferred" in warning and "Low headroom" in warning
        )
        extra = studio.tunings.autoeq_variant(
            window.item, sample, "Demo", "https://example.org/demo"
        )
        margin, _, warning = studio.tunings.preamp_check(extra["text"])
        assert margin >= 1 and not warning
        window.change(studio.tunings.append(window.item, extra), 0)
        app.processEvents()
        plot.compare.click()
        assert not plot.grab().isNull() and plot.visible_keys == (
            "Original",
            "V",
            "U",
            "W",
            extra["tuning"],
        )
        assert plot.active_key == extra["tuning"] and window.item["text"] == text
        assert window.pending_preview is None
        plot.legend[extra["tuning"]].click()
        assert plot.visible_keys == ("Original", "V", "U", "W")
        plot.legend[extra["tuning"]].click()
        window.select_tuning(0)
        plot.grab()
        assert extra["tuning"] in plot.visible_keys and plot.active_key == "Original"
        print("Preamp and AutoEQ comparison passed")
        extras = [extra]
        for source, hz in [("Second", 400), ("Demo", 2000)]:
            variant = studio.tunings.autoeq_variant(
                window.item,
                sample.replace("1000 Hz", f"{hz} Hz"),
                source,
                "https://example.org/demo",
            )
            extras.append(variant)
            window.change(studio.tunings.append(window.item, variant), 0)
        app.processEvents()
        plot.grab()
        names = tuple(v["tuning"] for v in extras)
        assert plot.visible_keys == ("Original", "V", "U", "W", *names)
        assert len({plot.colors[k] for k in plot.visible_keys}) == 7
        plot.pin = 900
        for key in ("Original", "V", "U", "W"):
            plot.legend[key].click()
        assert plot.visible_keys == names
        plot.legend[names[1]].click()
        window.select_tuning(0)
        app.processEvents()
        assert not plot.grab().isNull() and plot.visible_keys == (names[0], names[2])
        assert plot.pin == 900 and window.pending_preview is None
        plot.legend[names[1]].click()
        assert plot.visible_keys == names
        print("Multi-AutoEQ comparison passed")
        squig = dict(extra, signature="Squiglink", tuning="Squiglink · Demo")
        window.change(studio.tunings.append(window.item, squig), 0)
        app.processEvents()
        assert not plot.grab().isNull()
        assert plot.active_key == squig["tuning"]
        assert plot.visible_keys[-4:] == (*names, squig["tuning"])
        assert plot.source_labels[-1] == "Squiglink"
        plot.legend[squig["tuning"]].click()
        assert squig["tuning"] not in plot.visible_keys
        assert plot.active_key == squig["tuning"]
        assert window.check_button.isVisible() and window.check_task is None
        print("Squiglink comparison passed")
        transfer = studio.transfer
        example = studio.DATA / "sample.png"
        assert studio.QPixmap(str(studio.ROOT / "icon.svg")).save(str(example))
        demo = dict(window.item, photo=str(example))
        package = studio.DATA / "demo.dx5lib"
        transfer.save(package, transfer.snapshot([demo], 0, False))
        imported = transfer.load(package)
        dest = studio.DATA / "other"
        items, _ = transfer.restore(dest, imported, [], -1)
        assert (dest / "manual-preview").exists()
        assert Path(items[0]["photo"]).read_bytes() == example.read_bytes()
        assert items[0]["text"] == text
        assert items[0]["tunings"][-4:] == [*extras, squig]
        print("Portable library self-test passed")
        # Exercise the packaged search and fitter without contacting external sites.
        books = {"https://demo.squig.link/": ("Lab", [("Test IEM", "Test")])}
        setup = studio.iem_setup
        with (
            patch.object(setup, "catalogs", return_value=(books, [], [])),
            patch.object(
                studio.squig, "stereo_pair", return_value=([trace, trace], "")
            ),
        ):
            added, _ = setup.search(
                studio.DATA, "Test IEM", lambda _: None, lambda: False
            )
        transfer.validate([added], 0, False)
        window.change(added, 1)
        app.processEvents()
        assert plot.active_key == "Original"
        assert tuple(plot.sources) == ("Original", "V", "U", "W")
        assert window.pending_preview is None
        print("One-click IEM setup passed")
        assert window.fill_button.isVisible()
        partial = dict(
            added, tunings=added["tunings"][:2], selected=1, photo=str(example)
        )
        with (
            patch.object(setup, "catalogs", side_effect=lambda *_: (books, [], [])),
            patch.object(
                studio.squig, "stereo_pair", return_value=([trace, trace], "")
            ),
        ):
            filled, _ = setup.fill_missing(
                studio.DATA, partial, lambda _: None, lambda: False
            )
            assert dict(filled, tunings=filled["tunings"][:2]) == partial
            assert [v["tuning"] for v in filled["tunings"]] == [
                "V-shaped",
                "U-shaped",
                "W-shaped",
            ]
            again, _ = setup.fill_missing(
                studio.DATA, filled, lambda _: None, lambda: False
            )
            assert again == filled
        window.change(filled, 1)
        app.processEvents()
        assert plot.active_key == "V" and window.pending_preview is None
        assert window.item["photo"] == str(example)
        print("Fill missing passed")
        window.close()
        print("DX5 Studio self-test passed")


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        smoke_test()
    else:
        studio.main()
