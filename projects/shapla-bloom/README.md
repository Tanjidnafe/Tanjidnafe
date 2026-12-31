# Shapla Bloom

Bangladesh's national flower, the water lily, grown from about 575,000 points in the browser. The code typed beside it is the shader that is drawing it, and you can edit it while it runs.

![The open flower beside the shader code that draws it](docs/bloom.png)

No libraries and no build step: plain JavaScript, WebGL2 and GLSL.

## Run it

Open `index.html` in Chrome, Edge or Firefox.

## Use it

- **Drag** to turn the flower, **scroll or pinch** to zoom, **tap the water** to make a ripple.
- When the typing ends, **change a number in the code**. The flower updates straight away. If the code has a mistake, the line number is shown and the last working flower stays.
- **White, red and blue** buttons change the flower's colour.
- **Save reel** records a 15 second 1080 x 1920 video with the code underneath (MP4 or WebM, depending on the browser).

Good numbers to try: `2.39996` in `stamen()` (the golden angle), `0.215` in `blade()` (petal width), `1.30` in `blade()` (how tightly the bud closes).

## How it works

| File | Job |
| --- | --- |
| `src/flower.glsl.js` | The flower: stem, leaves, petals and stamens as short functions |
| `src/points.js` | Creates the points once and shuffles them |
| `src/renderer.js` | Draws the points, their reflection in the water, and the glow |
| `src/editor.js` | Types the code in time with the animation, then makes it editable |
| `src/recorder.js` | Puts the flower and code into one vertical video |
| `src/main.js` | Time, camera and buttons |

- Every point stores only its place on a part, such as "40% along petal 3". The vertex shader turns that into a position for the current moment, so nothing is sent to the graphics card again after loading.
- The points are shuffled. Drawing only the first part of the list thins every surface evenly, which is how the page keeps running on slower computers.
- Petals are flat blades bent along an arc. One value, `open`, moves the arc from a closed bud to an open flower.

Inspired by the "flower from code" reels by kodakku.ascii on Instagram. The flower and the code here are original.
