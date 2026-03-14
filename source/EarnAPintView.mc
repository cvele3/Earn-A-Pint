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

    // Bitmap resources loaded once at init (separate vars to avoid runtime type errors in array)
    private var mPintEmpty  as Graphics.BitmapType?;
    private var mPintLow    as Graphics.BitmapType?;
    private var mPintMedium as Graphics.BitmapType?;
    private var mPintHigh   as Graphics.BitmapType?;
    private var mPintFull   as Graphics.BitmapType?;

    // State updated by compute(), consumed by onUpdate()
    private var mCalories    as Number = 0;
    private var mPints       as Float  = 0.0f;
    private var mSpriteState as Number = 0; // STATE_EMPTY

    function initialize() {
        DataField.initialize();

        // Load all 5 beer mug sprite states once — never load inside onUpdate()
        mPintEmpty  = WatchUi.loadResource(Rez.Drawables.beer_mug_0) as WatchUi.BitmapResource;
        mPintLow    = WatchUi.loadResource(Rez.Drawables.beer_mug_1) as WatchUi.BitmapResource;
        mPintMedium = WatchUi.loadResource(Rez.Drawables.beer_mug_2) as WatchUi.BitmapResource;
        mPintHigh   = WatchUi.loadResource(Rez.Drawables.beer_mug_3) as WatchUi.BitmapResource;
        mPintFull   = WatchUi.loadResource(Rez.Drawables.beer_mug_4) as WatchUi.BitmapResource;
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

    // Return the bitmap for the given state (avoids array + cast at runtime)
    private function getSpriteForState(state as Number) as WatchUi.BitmapResource? {
        switch (state) {
            case STATE_EMPTY:  return mPintEmpty;
            case STATE_LOW:    return mPintLow;
            case STATE_MEDIUM: return mPintMedium;
            case STATE_HIGH:   return mPintHigh;
            case STATE_FULL:   return mPintFull;
            default:           return mPintEmpty;
        }
    }

    // Custom draw: pint glass sprite + pint value + calorie hint
    function onUpdate(dc as Graphics.Dc) as Void {
        var w  = dc.getWidth();
        var h  = dc.getHeight();
        var cx = w / 2;
        // Shift the whole group down slightly so it feels centred on the
        // round screen (geometric centre reads visually high on a circle)
        var cy = (h / 2) + 15;

        // Black background (high contrast, outdoor-readable)
        dc.setColor(Graphics.COLOR_BLACK, Graphics.COLOR_BLACK);
        dc.clear();

        // Draw the pint glass sprite — centred horizontally, above the number
        var sprite = getSpriteForState(mSpriteState);
        if (sprite != null) {
            var sw = sprite.getWidth();
            var sh = sprite.getHeight();
            var spriteX = cx - (sw / 2) + 10;
            var spriteY = cy - sh - 8;
            dc.drawBitmap(spriteX, spriteY, sprite);
        }

        // Primary: cumulative pint value (e.g. "2.4")
        dc.setColor(Graphics.COLOR_WHITE, Graphics.COLOR_TRANSPARENT);
        dc.drawText(
            cx,
            cy,
            Graphics.FONT_NUMBER_MEDIUM,
            mPints.format("%.1f"),
            Graphics.TEXT_JUSTIFY_CENTER
        );

        // Secondary: raw calorie count (small, bottom area)
        dc.setColor(Graphics.COLOR_LT_GRAY, Graphics.COLOR_TRANSPARENT);
        dc.drawText(
            cx,
            cy + 42,
            Graphics.FONT_SMALL,
            mCalories.toString() + " kcal",
            Graphics.TEXT_JUSTIFY_CENTER
        );
    }
}
