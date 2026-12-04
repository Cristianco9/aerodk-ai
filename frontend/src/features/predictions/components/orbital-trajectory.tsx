type OrbitalFeatures = Record<string, number>;

const EARTH_RADIUS_KM = 6371;
const ORBIT_RADIUS_PX = 205;

export function OrbitalTrajectory({ features, deltaA, horizonHours }: { features: OrbitalFeatures; deltaA: number; horizonHours: number }) {
  const altitude = finiteOr(features.altitude_km, 420);
  const eccentricity = Math.min(0.2, Math.max(0, finiteOr(features.eccentricity, 0)));
  const inclination = degrees(finiteOr(features.inclination_deg, 0));
  const raan = degrees(finiteOr(features.raan_deg, 0));
  const meanMotion = Math.max(0, finiteOr(features.mean_motion_rev_per_day, 0));
  const currentAxis = EARTH_RADIUS_KM + altitude;
  const predictedAxis = Math.max(1, currentAxis + deltaA);
  const scale = ORBIT_RADIUS_PX / Math.max(currentAxis, predictedAxis);
  const earthRadius = EARTH_RADIUS_KM * scale;
  const currentPath = orbitPath(currentAxis, eccentricity, inclination, raan, scale);
  const predictedPath = orbitPath(predictedAxis, eccentricity, inclination, raan, scale);
  const elapsedTurns = meanMotion * horizonHours / 24;
  const endAngle = (elapsedTurns % 1) * Math.PI * 2;
  const endPoint = projectOrbitPoint(predictedAxis, eccentricity, inclination, raan, endAngle, scale);
  const currentPoint = projectOrbitPoint(currentAxis, eccentricity, inclination, raan, 0, scale);
  const predictedAltitude = predictedAxis - EARTH_RADIUS_KM;

  return <section className="orbital-trajectory" aria-labelledby="trajectory-title">
    <div className="orbital-trajectory-heading"><div><span className="classroom-status-label">VISTA ORBITAL</span><h2 id="trajectory-title">Trayectoria estimada del satélite</h2><p>Una órbita actual y otra calculada con el cambio estimado del modelo.</p></div>
      <div className="orbit-legend"><span><i className="orbit-legend-current"/>Órbita de entrada</span><span><i className="orbit-legend-predicted"/>Órbita estimada</span></div>
    </div>
    <svg className="orbital-trajectory-svg" viewBox="0 0 820 500" role="img" aria-label={`Comparación ilustrativa de la órbita actual y la estimada, con cambio de semieje de ${deltaA.toFixed(2)} kilómetros`}>
      <defs>
        <radialGradient id="earth-fill" cx="32%" cy="28%"><stop offset="0" stopColor="#4389a1"/><stop offset=".55" stopColor="#174765"/><stop offset="1" stopColor="#0b2238"/></radialGradient>
        <radialGradient id="earth-glow"><stop offset=".68" stopColor="#39b3d0" stopOpacity="0"/><stop offset="1" stopColor="#39b3d0" stopOpacity=".3"/></radialGradient>
        <clipPath id="earth-clip"><circle cx="410" cy="250" r={earthRadius}/></clipPath>
      </defs>
      <rect width="820" height="500" rx="18" fill="#071522"/>
      {Array.from({ length: 36 }, (_, index) => {
        const x = (index * 137 + 41) % 800 + 10;
        const y = (index * 83 + 29) % 480 + 10;
        return <circle key={index} cx={x} cy={y} r={index % 5 === 0 ? 1.6 : 1} fill="#b7d5e0" opacity={index % 3 === 0 ? .7 : .32}/>;
      })}
      <circle cx="410" cy="250" r={earthRadius + 12} fill="url(#earth-glow)"/>
      <path d={currentPath} fill="none" stroke="#9dc8d4" strokeWidth="2" strokeDasharray="7 9" opacity=".8"/>
      <path d={predictedPath} fill="none" stroke="#c5f26d" strokeWidth="3"/>
      <circle r="4" fill="#d7ff79" aria-hidden="true"><animateMotion path={predictedPath} dur="18s" repeatCount="indefinite"/></circle>
      <circle cx="410" cy="250" r={earthRadius} fill="url(#earth-fill)" stroke="#78bed1" strokeWidth="1.3"/>
      <g clipPath="url(#earth-clip)" fill="none" stroke="#79c7cb" strokeWidth="1" opacity=".28">
        <ellipse cx="410" cy="250" rx={earthRadius * .42} ry={earthRadius}/>
        <ellipse cx="410" cy="250" rx={earthRadius * .78} ry={earthRadius}/>
        <ellipse cx="410" cy="250" rx={earthRadius} ry={earthRadius * .36}/>
        <ellipse cx="410" cy="250" rx={earthRadius} ry={earthRadius * .72}/>
        <path d={`M ${410 - earthRadius} 250 Q 410 ${250 - earthRadius * .2} ${410 + earthRadius} 250`}/>
      </g>
      <circle cx={currentPoint.x} cy={currentPoint.y} r="5" fill="#b9e8f1" stroke="#071522" strokeWidth="2"/>
      <g transform={`translate(${endPoint.x} ${endPoint.y}) rotate(-35)`}>
        <path d="M 0 -13 L 6 7 L 0 4 L -6 7 Z" fill="#d7ff79" stroke="#071522" strokeWidth="1.6"/>
        <circle r="11" fill="none" stroke="#d7ff79" strokeOpacity=".45"/>
      </g>
      <g className="orbit-scene-caption"><circle cx="30" cy="34" r="4" fill="#62c4dd"/><text x="43" y="39">TIERRA</text><text x="790" y="39" textAnchor="end">PREVISIÓN: {horizonHours} H</text></g>
    </svg>
    <div className="orbital-trajectory-facts">
      <div><span>Altitud de entrada</span><strong>{altitude.toFixed(1)} km</strong></div>
      <div><span>Cambio de semieje estimado</span><strong>{formatSigned(deltaA)} km</strong></div>
      <div><span>Altitud estimada</span><strong>{predictedAltitude.toFixed(1)} km</strong></div>
      <div><span>Inclinación</span><strong>{inclinationDegrees(inclination)}°</strong></div>
    </div>
    <p className="classroom-note">Visualización orbital simplificada a partir de los valores ingresados y la estimación del modelo. No es una propagación orbital precisa ni una predicción operacional.</p>
  </section>;
}

function orbitPath(axis: number, eccentricity: number, inclination: number, raan: number, scale: number) {
  return Array.from({ length: 181 }, (_, index) => {
    const point = projectOrbitPoint(axis, eccentricity, inclination, raan, index * Math.PI / 90, scale);
    return `${index === 0 ? "M" : "L"} ${point.x.toFixed(2)} ${point.y.toFixed(2)}`;
  }).join(" ") + " Z";
}

function projectOrbitPoint(axis: number, eccentricity: number, inclination: number, raan: number, anomaly: number, scale: number) {
  const radius = axis * (1 - eccentricity ** 2) / (1 + eccentricity * Math.cos(anomaly));
  const xOrbital = radius * Math.cos(anomaly);
  const yOrbital = radius * Math.sin(anomaly);
  const x = Math.cos(raan) * xOrbital - Math.sin(raan) * Math.cos(inclination) * yOrbital;
  const y = Math.sin(raan) * xOrbital + Math.cos(raan) * Math.cos(inclination) * yOrbital;
  const z = Math.sin(inclination) * yOrbital;
  return { x: 410 + (x * .92 + y * .25) * scale, y: 250 - (z * .78 - y * .12) * scale };
}

function finiteOr(value: number | undefined, fallback: number) { return typeof value === "number" && Number.isFinite(value) ? value : fallback; }
function degrees(value: number) { return value * Math.PI / 180; }
function inclinationDegrees(radians: number) { return (radians * 180 / Math.PI).toFixed(1); }
function formatSigned(value: number) { return `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value).toFixed(2)}`; }
