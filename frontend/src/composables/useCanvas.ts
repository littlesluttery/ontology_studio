import { onBeforeUnmount, shallowRef } from 'vue'
import { Graph } from '@antv/x6'

export interface CanvasLayoutNode {
  id: string
  x: number
  y: number
}

/**
 * X6 图实例生命周期与基础操作封装。
 * 视口与选中态由 canvas store 持有，图实例不保存业务数据副本。
 */
export function useCanvas() {
  const graph = shallowRef<Graph | null>(null)

  function create(container: HTMLElement): Graph {
    const instance: Graph = new Graph({
      container,
      autoResize: true,
      background: { color: 'transparent' },
      grid: { visible: true, type: 'dot', size: 20, args: { color: '#DDE3EC', thickness: 1 } },
      panning: { enabled: true, eventTypes: ['leftMouseDown', 'mouseWheel'] },
      mousewheel: { enabled: true, modifiers: ['ctrl', 'meta'], minScale: 0.3, maxScale: 2 },
      connecting: {
        snap: true,
        allowBlank: false,
        allowLoop: false,
        allowMulti: false,
        highlight: true,
        connector: { name: 'smooth' },
        connectionPoint: 'boundary',
        createEdge: () => instance.createEdge({
          attrs: { line: { stroke: '#94A3B8', strokeWidth: 1.6, targetMarker: { name: 'classic', size: 7 } } },
          zIndex: 0,
        }),
      },
      interacting: { edgeLabelMovable: false },
    })
    graph.value = instance
    return instance
  }

  function destroy(): void {
    graph.value?.dispose()
    graph.value = null
  }

  function fitView(padding = 40): void {
    graph.value?.zoomToFit({ padding, maxScale: 1.2 })
  }

  function centerContent(): void {
    graph.value?.centerContent()
  }

  function zoom(delta: number): void {
    graph.value?.zoom(delta)
  }

  function applyLayout(nodes: CanvasLayoutNode[], preserveViewport = true): void {
    const instance = graph.value
    if (!instance) {
      return
    }
    const viewport = preserveViewport ? instance.getGraphArea() : null
    const positions = new Map(nodes.map((node) => [node.id, node]))
    instance.getNodes().forEach((node) => {
      const position = positions.get(node.id)
      if (position) {
        node.position(position.x, position.y)
      }
    })
    if (viewport) {
      instance.zoomToFit({ padding: 40, maxScale: 1.1 })
    }
  }

  onBeforeUnmount(destroy)

  return { graph, create, destroy, fitView, centerContent, zoom, applyLayout }
}
