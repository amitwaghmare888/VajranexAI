# VAJRANEX brand mark

![VAJRANEX mark](vajra-mark.svg)

`vajra-mark.svg` is the brand master (64x64). It carries an embedded content-credentials
`<metadata>` block; keep the file as it is and never copy that block into app code or icons.

In the app the mark is the `LogoMark` component (`frontend/src/shared/ui/logo-mark.tsx`); the
favicon is `frontend/public/favicon.svg` (the simplified variant, no metadata).

## Meaning
- **Vajra**: the indestructible diamond-thunderbolt. The faceted white diamond stands for
  evidence that holds up under scrutiny.
- **Cyan core**: the conclusion that the evidence converges on. It sits where the facets meet.
- **Indigo square**: the product's single accent colour, the same indigo as the console.

## Colours
| Part | Value |
|---|---|
| Square, top to bottom gradient | `#6D70F5` to `#4F46E5` |
| Sheen (top half) | `#FFFFFF` at 18% fading to 0% |
| Diamond | `#FFFFFF` |
| Girdle line and facets | `#4F46E5` (facet fill 22%, facet lines 45%) |
| Core | `#67E8F9` |
| Browser theme colour (canvas) | `#0B0D10` |

## Sizes
| Size | Variant | Where |
|---|---|---|
| 21px and up | Full: facet lines and the hairline edge | Sidebar header (28px), auth pages (32px) |
| 16 to 20px | Simplified: no thin lines, thicker girdle, larger core | Favicon, inline icons |

Minimum size is **16px**. Below that the diamond stops reading as a shape.

## Clear space
Keep empty space around the mark of at least **25% of its size** on every side (8px around a
32px mark). Next to the product name, the gap is 10px (`gap-2.5`) at 28 to 32px.

## Do not
- Do not recolour the square, the diamond or the core, or put the mark on a gradient or photo.
- Do not add glow, drop shadow, outline or animation.
- Do not stretch, rotate, crop or change the corner radius.
- Do not use the full variant below 21px or the simplified variant above 20px.
- Do not rebuild the mark from the letter "V" or use the old "V" square.
- Do not copy the master's `<metadata>` block into the app, favicons or other assets.
