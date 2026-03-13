import Toybox.WatchUi;
import Toybox.Graphics;
import Toybox.Activity;
import Toybox.Lang;

//
// EarnAPintView — Connect IQ Data Field for Garmin Forerunner 255
//
// Converts workout calories into a pint-equivalent value.
// Displays a filling pint glass sprite + cumulative pint total.
//
// Sprite states cycle per pint based on fractional progress:
//   0–24%  → empty
//   25–49% → low
//   50–74% → medium
//   75–99% → high
//   ~100%  → full (at pint boundary)
//
class EarnAPintView extends WatchUi.DataField {

    // Approx kcal in one UK pint of standard lager (~4.5% ABV, 568 ml)
    private const KCAL_PER_PINT as Float = 182.0f;

    // Sprite state indices — must match mSprites array order
    private const STATE_EMPTY  as Number = 0;
    private const STATE_LOW    as Number = 1;
    private const STATE_MEDIUM as Number = 2;
    private const STATE_HIGH   as Number = 3;
    private const STATE_FULL   as Number = 4;

    // Bitmap resources loaded once at init
    private var mSprites as Array = [];

    // State updated by compute(), consumed by onUpdate()
    private var mCalories    as Number = 0;
    private var mPints       as Float  = 0.0f;
    private var mSpriteState as Number = 0; // STATE_EMPTY

    function initialize() {
        DataField.initialize();

        // Load all 5 pint sprite states once — never load inside onUpdate()
        mSprites = [
            WatchUi.loadResource(Rez.Drawables.pint_empty)  as WatchUi.BitmapResource,
            WatchUi.loadResource(Rez.Drawables.pint_low)    as WatchUi.BitmapResource,
            WatchUi.loadResource(Rez.Drawables.pint_medium) as WatchUi.BitmapResource,
            WatchUi.loadResource(Rez.Drawables.pint_high)   as WatchUi.BitmapResource,
            WatchUi.loadResource(Rez.Drawables.pint_full)   as WatchUi.BitmapResource
        ];
    }

    // Called by the system on each GPS/sensor data update.
    // Stores computed state; onUpdate() reads it for rendering.
    function compute(info as Activity.Info) as Numeric? {
        // Guard: calories is null at activity startup / no GPS lock
        if (info.calories == null) {
            mCalories    = 0;
            mPints       = 0.0f;
            mSpriteState = STATE_EMPTY;
            return null;
        }

        mCalories = info.calories;
        mPints    = mCalories.toFloat() / KCAL_PER_PINT;

        // Fractional progress toward the NEXT pint (0.0 to <1.0)
        // e.g. mPints=2.4 → fraction=0.4 (40% toward next pint)
        var fraction = mPints - mPints.toNumber().toFloat();

        if (fraction < 0.25f) {
            mSpriteState = STATE_EMPTY;
        } else if (fraction < 0.50f) {
            mSpriteState = STATE_LOW;
        } else if (fraction < 0.75f) {
            mSpriteState = STATE_MEDIUM;
        } else {
            mSpriteState = STATE_HIGH;
        }

        // At the exact pint boundary: fraction wraps near 0 but a pint is complete
        if (mPints >= 1.0f && fraction < 0.01f) {
            mSpriteState = STATE_FULL;
        }

        return mPints;
    }

    // Custom draw: pint glass sprite + pint value + calorie hint
    function onUpdate(dc as Graphics.Dc) as Void {
        var w  = dc.getWidth();
        var h  = dc.getHeight();
        var cx = w / 2;

        // Black background (high contrast, outdoor-readable)
        dc.setColor(Graphics.COLOR_BLACK, Graphics.COLOR_BLACK);
        dc.clear();

        // Draw the pint glass sprite — centered horizontally, upper area
        var sprite = mSprites[mSpriteState] as WatchUi.BitmapResource;
        var sw = sprite.getWidth();
        var sh = sprite.getHeight();
        var spriteX = cx - (sw / 2);
        var spriteY = (h / 2) - sh - 10;   // just above center
        dc.drawBitmap(spriteX, spriteY, sprite);

        // Primary: cumulative pint value (e.g. "2.4")
        dc.setColor(Graphics.COLOR_WHITE, Graphics.COLOR_TRANSPARENT);
        dc.drawText(
            cx,
            h / 2,
            Graphics.FONT_NUMBER_MEDIUM,
            mPints.format("%.1f"),
            Graphics.TEXT_JUSTIFY_CENTER
        );

        // Secondary: raw calorie count (small, bottom area)
        dc.setColor(Graphics.COLOR_LT_GRAY, Graphics.COLOR_TRANSPARENT);
        dc.drawText(
            cx,
            (h / 2) + 42,
            Graphics.FONT_SMALL,
            mCalories.toString() + " kcal",
            Graphics.TEXT_JUSTIFY_CENTER
        );
    }
}
