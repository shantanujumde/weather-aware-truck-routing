import type { CanvasSource, Map as MapLibreMap } from "maplibre-gl";
import type { Heatmap, HeatLayer, LonLat } from "../api";
import { blendHours, buildField, paintField, type Field } from "./field";
import { buildPalette, SCALES } from "./palettes";

const ID = "heatmap";

/** Draws the forecast as one image on the map. Changing the hour makes no network requests. */
export class HeatmapLayer {
  private readonly canvas = document.createElement("canvas");
  private readonly context: CanvasRenderingContext2D;
  private readonly image: ImageData;
  private readonly field: Field;
  private readonly values: Float32Array;
  private readonly palettes = new Map<HeatLayer, Uint8ClampedArray>();

  constructor(
    private readonly map: MapLibreMap,
    private readonly heatmap: Heatmap,
    paths: LonLat[][],
    beforeLayer?: string,
  ) {
    this.field = buildField(heatmap.grid, paths, heatmap.half_width_miles);
    this.canvas.width = this.field.width;
    this.canvas.height = this.field.height;
    this.context = this.canvas.getContext("2d")!;
    this.image = this.context.createImageData(this.field.width, this.field.height);
    this.values = new Float32Array(heatmap.grid.cells.length);

    map.addSource(ID, {
      type: "canvas",
      canvas: this.canvas,
      coordinates: this.field.corners,
      animate: false,
    });
    map.addLayer(
      { id: ID, type: "raster", source: ID, paint: { "raster-fade-duration": 0 } },
      beforeLayer,
    );
  }

  draw(hour: number, layer: HeatLayer): void {
    blendHours(this.heatmap.layers[layer], hour, this.values);
    paintField(this.field, this.values, this.palette(layer), SCALES[layer].max, this.image.data);
    this.context.putImageData(this.image, 0, 0);
    // The source copies the canvas only while playing. This copies it once.
    const source = this.map.getSource<CanvasSource>(ID);
    source?.play();
    source?.pause();
  }

  setVisible(visible: boolean): void {
    this.map.setLayoutProperty(ID, "visibility", visible ? "visible" : "none");
  }

  remove(): void {
    if (this.map.getLayer(ID)) this.map.removeLayer(ID);
    if (this.map.getSource(ID)) this.map.removeSource(ID);
  }

  private palette(layer: HeatLayer): Uint8ClampedArray {
    let palette = this.palettes.get(layer);
    if (!palette) {
      palette = buildPalette(SCALES[layer]);
      this.palettes.set(layer, palette);
    }
    return palette;
  }
}
