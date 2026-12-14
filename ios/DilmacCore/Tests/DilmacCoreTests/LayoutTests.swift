// Port of SplitTest in pc/tests/test_ocr.py (GTA VI layout).
@testable import DilmacCore
import XCTest

final class LayoutTests: XCTestCase {
    private let d = Layout(left: 0.15, top: 0.75, width: 0.68, height: 0.22, centerTol: 0.02, objectiveY: 0.925)

    /// A line given relative to the picture, converted to the region like OCR returns it.
    private func line(_ t: String, _ x: Double, _ y: Double, _ w: Double, _ h: Double = 0.029) -> OcrLine {
        let b = d.toRegion(Box(x, y, w, h))
        return OcrLine(t, b.x, b.y, b.w, b.h)
    }

    func testSpeechObjectivePhoneSplit() {
        let a = d.classify([
            line("Girl. Stop. Rent is coming.", 0.624, 0.759, 0.125),
            line("You know, you really didn't have to go this far, man.", 0.287, 0.885, 0.426),
            line("Go to the docks", 0.447, 0.950, 0.107, 0.0175),
        ])
        XCTAssertEqual(Layout.joined(a.speech), "You know, you really didn't have to go this far, man.")
        XCTAssertEqual(Layout.joined(a.objective), "Go to the docks")
        XCTAssertEqual(a.dropped.map(\.text), ["Girl. Stop. Rent is coming."])
    }

    func testColorSplitLineMerges() {
        let a = d.classify([line("Pick up", 0.45, 0.949, 0.045, 0.02), line("Dr. Bill", 0.498, 0.949, 0.052, 0.02)])
        XCTAssertEqual(Layout.joined(a.objective), "Pick up Dr. Bill")
    }

    func testAdjacentSignDropped() {
        let a = d.classify([
            line("You, give me the money.", 0.399, 0.833, 0.204),
            line("PlßWASSER", 0.629, 0.830, 0.066, 0.031),
            line("Yeah, yeah, whatever you want!", 0.372, 0.886, 0.256),
        ])
        XCTAssertEqual(Layout.joined(a.speech), "You, give me the money. Yeah, yeah, whatever you want!")
        let k = Layout.bounding(a.speech)!
        XCTAssertEqual(k.y, 0.833, accuracy: 0.0005)
        XCTAssertEqual(k.y + k.h, 0.915, accuracy: 0.0005)
    }

    func testJunkOnBothSidesKeepsCenter() {
        let a = d.classify([
            line("ollision damage.", 0.10, 0.884, 0.10),
            line("What's the plan?", 0.432, 0.884, 0.136),
            line("GRANGER 36", 0.80, 0.884, 0.10),
        ])
        XCTAssertEqual(Layout.joined(a.speech), "What's the plan?")
    }

    /// Port of test_hud_text_mid_picture_dropped and test_prompt_with_lower_case_icon_in_subtitle_band (2026-12-15:
    /// GTA VI's button prompts mid-picture were read in the wide band and their translation was shown there).
    func testHudTextDropped() {
        let w = Layout(left: 0.04, top: 0.50, width: 0.92, height: 0.48, centerTol: 0.02, objectiveY: 0.925,
                       speechTop: 0.68, capsHud: true)
        func at(_ t: String, _ y: Double, _ width: Double = 0.12) -> OcrLine {
            let b = w.toRegion(Box(0.5 - width / 2, y, width, 0.027))
            return OcrLine(t, b.x, b.y, b.w, b.h)
        }
        let a = w.classify([
            at("Okay, which one of us is driving?", 0.52, 0.3), // mid-picture: never a subtitle
            at("@ HAND OVER BAG", 0.82),                        // a prompt in the subtitle band
            at("Lucia: You drive. I'll hold the bag.", 0.855, 0.3),
            at("GO! go!", 0.885, 0.08),
        ])
        XCTAssertEqual(Layout.joined(a.speech), "Lucia: You drive. I'll hold the bag. GO! go!")
        XCTAssertEqual(a.dropped.map(\.text), ["Okay, which one of us is driving?", "@ HAND OVER BAG"])
        let b = w.classify([at("you DRIVE O FENCE LOOT", 0.80, 0.2), at("Yo! In here!", 0.86)])
        XCTAssertEqual(Layout.joined(b.speech), "Yo! In here!")
        XCTAssertEqual(b.dropped.map(\.text), ["you DRIVE O FENCE LOOT"])
    }

    func testCapsHud() {
        for t in ["HAND OVER BAG", "@ STASH BAG", "O FENCE LOOT", "ZENITH", "NIPPER .38 PISTOL", "e HAND OVER BAG",
                  "you DRIVE O FENCE LOOT", "a STOW STASH BAG ($560)"] {
            XCTAssertTrue(Layout.isCapsHud(t), t)
        }
        for t in ["Jason: GO! GO!", "Okay.", "OK", "NO.", "42", "Lucia: Yup.", "GO! go!", "I got the FIB on my back",
                  "In Spanish: Both of you, back up!", "Let's go"] {
            XCTAssertFalse(Layout.isCapsHud(t), t)
        }
    }

    func testHudRulesOffByDefault() {
        XCTAssertEqual(Layout.joined(d.classify([line("STASH BAG", 0.45, 0.80, 0.1)]).speech), "STASH BAG")
    }

    func testOldRuleWithoutLayout() {
        let a = Layout().classify([OcrLine("SELECT BACK", 0.80, 0.9, 0.15, 0.1), OcrLine("Hello there.", 0.40, 0.5, 0.2, 0.1)])
        XCTAssertEqual(Layout.joined(a.speech), "Hello there.")
    }
}
