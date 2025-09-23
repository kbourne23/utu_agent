import React, { useEffect, useState } from 'react';
import mermaid from 'mermaid';
import BrokenImagePlaceholder from './BrokenImagePlaceholder';

interface MermaidProps {
  chart: string;
  mermaidId: string;
}

// Initialize Mermaid once with default config
mermaid.initialize({
  startOnLoad: false, // We'll handle rendering manually
  theme: 'default',
  securityLevel: 'loose',
  fontFamily: 'Arial, sans-serif',
  logLevel: 'error', // Reduce console noise
  flowchart: {
    useMaxWidth: true,
    htmlLabels: true,
  },
  pie: {
    useMaxWidth: true,
  },
  // themeCSS: `
  //   .node rect, .node circle, .node polygon {
  //     stroke: var(--mermaid-node, #4a6cf7) !important;
  //     fill: var(--mermaid-bg, #ffffff) !important;
  //   }
  //   .node text {
  //     fill: var(--mermaid-text, #213547) !important;
  //   }
  //   .edgePath path {
  //     stroke: var(--mermaid-node, #4a6cf7) !important;
  //   }
  // `,
});

const Mermaid: React.FC<MermaidProps> = ({ chart, mermaidId }) => {
  const [wasOK, setWasOK] = useState(false);
  const [svg, setSvg] = useState("");
  const [error, setError] = useState<string | null>(null);

  let parseOptions = {
    suppressErrors: false, // Changed to false to get error details
  };

  const renderChart = async () => {
    try {
      const { svg } = await mermaid.render("mermaidDiv" + mermaidId, chart);
      return svg;
    } catch (err) {
      console.error('Mermaid render error:', err);
      throw err;
    }
  };

  const validateChart = async () => {
    try {
      console.log('Validating Mermaid chart:', chart);
      const isOk = await mermaid.parse(chart, parseOptions);
      console.log('Mermaid validation result:', isOk);
      return !(!isOk);
    } catch (err) {
      console.error('Mermaid parse error:', err);
      console.error('Chart content:', chart);
      setError(err instanceof Error ? err.message : String(err));
      return false;
    }
  };

  const renderChartAsync = async () => {
    try {
      console.log('Rendering Mermaid chart...');
      const svg = await renderChart();
      console.log('Mermaid render successful, SVG length:', svg.length);
      setSvg(svg);
      setWasOK(true);
      setError(null);
    } catch (err) {
      console.error('Mermaid render async error:', err);
      console.error('Failed chart content:', chart);
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  useEffect(() => {
    const try_render = async () => {
      setError(null);
      const isOk = await validateChart();
      if (isOk && !wasOK) {
        setWasOK(true);
      }
      if (chart && isOk) {
        renderChartAsync();
      }
    };
    try_render();
  }, [chart]);

  return (
    <div className="mermaid-container">
      {wasOK && !error ? (
        <div className="mermaid" dangerouslySetInnerHTML={{ __html: svg }} />
      ) : (
        <div className="mermaid-error">
          <BrokenImagePlaceholder
            src={chart}
            alt="Mermaid Chart Error"
          />
          {error && (
            <div className="mermaid-error-details" style={{
              marginTop: '8px',
              padding: '8px',
              backgroundColor: '#fee',
              border: '1px solid #fcc',
              borderRadius: '4px',
              fontSize: '12px',
              color: '#c33'
            }}>
              <strong>Mermaid Error:</strong><br />
              {error}
              <br /><br />
              <strong>Chart Content:</strong><br />
              <pre style={{ whiteSpace: 'pre-wrap', fontSize: '11px' }}>
                {chart}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default Mermaid;
