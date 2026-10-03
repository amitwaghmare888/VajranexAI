// The parts of d3-force-3d (force-graph's d3-force fork, which ships no types) the graph uses.
declare module 'd3-force-3d' {
  /** A d3 force: called every tick with the simulation's alpha. */
  export interface Force<N> {
    (alpha: number): void
    initialize?: (nodes: N[], ...args: unknown[]) => void
  }
  export interface ManyBodyForce<N> extends Force<N> {
    strength(): (node: N) => number
    strength(value: number): this
    distanceMax(): number
    distanceMax(value: number): this
    theta(): number
    theta(value: number): this
  }
  export interface CollideForce<N> extends Force<N> {
    radius(): (node: N) => number
  }
  export interface PositionForce<N> extends Force<N> {
    strength(): (node: N) => number
    strength(value: number): this
  }
  export function forceManyBody<N>(): ManyBodyForce<N>
  export function forceCollide<N>(radius: (node: N) => number): CollideForce<N>
  export function forceX<N>(x: number): PositionForce<N>
  export function forceY<N>(y: number): PositionForce<N>
}
