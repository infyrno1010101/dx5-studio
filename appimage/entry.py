"""AppImage entry point and hardware-free packaged application check."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import studio


def smoke_test():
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
        assert not plot.grab().isNull() and plot.visible_keys == ("Original", "AutoEQ")
        assert plot.active_key == "AutoEQ" and window.item["text"] == text
        assert window.pending_preview is None
        print("Preamp and AutoEQ comparison passed")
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
        assert items[0]["tunings"][-1] == extra
        print("Portable library self-test passed")
        window.close()
        print("DX5 Studio self-test passed")


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        smoke_test()
    else:
        studio.main()
