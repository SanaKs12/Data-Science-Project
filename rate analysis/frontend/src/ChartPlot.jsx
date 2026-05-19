/**
 * Vite ESM interop: `react-plotly.js` CJS default can appear as `{ default: Component }`.
 * Unwrap so JSX receives a real component (fixes "Element type is invalid ... got: object").
 */
import ReactPlotly from 'react-plotly.js'

const Plot =
  typeof ReactPlotly === 'function'
    ? ReactPlotly
    : ReactPlotly?.default ?? ReactPlotly

export default function ChartPlot(props) {
  if (typeof Plot !== 'function') {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
        Chart could not load (Plot export was not a component).
      </div>
    )
  }
  return <Plot {...props} />
}
