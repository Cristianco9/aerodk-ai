"use client";

import { useEffect, useRef, useState } from "react";

type OrbitalFeatures = Record<string, number>;

const EARTH_RADIUS_KM = 6371;
const ORBIT_RADIUS_PX = 205;
const SCENE_CENTER_Y = 250;
const CHECKPOINTS = [0, 0.25, 0.5, 0.75, 1];
const SIMULATION_DURATION_MS = 180_000;

export function OrbitalTrajectory({ features, deltaA, horizonHours }: { features: OrbitalFeatures; deltaA: number | null; horizonHours: number }) {
  const altitude = finiteOr(features.altitude_km, 420);
  const eccentricity = Math.min(0.2, Math.max(0, finiteOr(features.eccentricity, 0)));
  const inclination = degrees(finiteOr(features.inclination_deg, 0));
  const raan = degrees(finiteOr(features.raan_deg, 0));
  const meanMotion = Math.max(0, finiteOr(features.mean_motion_rev_per_day, 0));
  const currentAxis = EARTH_RADIUS_KM + altitude;
  const predictedAxis = Math.max(1, currentAxis + (deltaA ?? 0));
  const scale = ORBIT_RADIUS_PX / Math.max(currentAxis, predictedAxis);
  const earthRadius = EARTH_RADIUS_KM * scale;
  const currentOrbit = orbitSegments(currentAxis, eccentricity, inclination, raan, scale);
  const predictedOrbit = orbitSegments(predictedAxis, eccentricity, inclination, raan, scale);
  const orbitalPeriodHours = meanMotion > 0 ? 24 / meanMotion : null;
  const isPrediction = deltaA !== null;
  const estimatedDelta = deltaA ?? 0;
  const predictedPerigeeAltitude = predictedAxis * (1 - eccentricity) - EARTH_RADIUS_KM;
  const [simulationProgress, setSimulationProgress] = useState(0);
  const [simulationPlaying, setSimulationPlaying] = useState(true);
  const progressRef = useRef(0);
  useEffect(() => {
    if (!simulationPlaying) return;
    const started = performance.now() - progressRef.current * SIMULATION_DURATION_MS;
    const timer = window.setInterval(() => {
      const progress = ((performance.now() - started) % SIMULATION_DURATION_MS) / SIMULATION_DURATION_MS;
      progressRef.current = progress;
      setSimulationProgress(progress);
    }, 100);
    return () => window.clearInterval(timer);
  }, [altitude, eccentricity, inclination, raan, meanMotion, estimatedDelta, horizonHours, simulationPlaying]);
  const simulationHours = simulationProgress * horizonHours;
  const initialMotion = meanMotion || 24 / periodFromAxis(currentAxis);
  const finalMotion = 24 / periodFromAxis(predictedAxis);
  const turns = horizonHours / 24 * (initialMotion * simulationProgress + (finalMotion - initialMotion) * simulationProgress ** 2 / 2);
  const trueAnomaly = turns * Math.PI * 2;
  const liveAxis = currentAxis + estimatedDelta * simulationProgress;
  const telemetry = orbitTelemetry(liveAxis, eccentricity, inclination, raan, trueAnomaly);
  const livePoint = projectOrbitPoint(liveAxis, eccentricity, inclination, raan, trueAnomaly, scale);
  const finalTurns = horizonHours / 24 * (initialMotion + (finalMotion - initialMotion) / 2);
  const finalAnomaly = finalTurns * Math.PI * 2;
  const finalPoint = projectOrbitPoint(predictedAxis, eccentricity, inclination, raan, finalAnomaly, scale);
  const recentTrail = orbitArcSegments(liveAxis, eccentricity, inclination, raan, trueAnomaly - 0.58, trueAnomaly, scale);

  const rows = CHECKPOINTS.map((fraction) => {
    const time = horizonHours * fraction;
    const angle = ((meanMotion * time / 24) % 1) * Math.PI * 2;
    const axisAtTime = currentAxis + (deltaA ?? 0) * fraction;
    const orbitalRadius = axisAtTime * (1 - eccentricity ** 2) / (1 + eccentricity * Math.cos(angle));
    return { time, angle: (angle * 180 / Math.PI + 360) % 360, axis: axisAtTime, altitude: orbitalRadius - EARTH_RADIUS_KM };
  });

  return <section className="orbital-trajectory" aria-labelledby="trajectory-title">
    <div className="orbital-trajectory-heading"><div><span className="classroom-status-label">{isPrediction ? "RESULTADO DEL MODELO" : "VISTA PREVIA EN VIVO"}</span><h2 id="trajectory-title">Trayectoria orbital del satélite</h2><p>{isPrediction ? `Órbita estimada durante las próximas ${horizonHours} horas.` : "La gráfica cambia al editar los parámetros. Calcula la predicción para ver el efecto estimado del modelo."}</p></div>
      <div className="orbit-heading-actions"><div className="orbit-legend"><span><i className="orbit-legend-current"/>Órbita inicial</span>{isPrediction && <span><i className="orbit-legend-predicted"/>Órbita estimada</span>}</div><button type="button" className="orbit-playback" onClick={() => setSimulationPlaying((playing) => !playing)} aria-label={simulationPlaying ? "Pausar simulación orbital" : "Reanudar simulación orbital"}>{simulationPlaying ? "Ⅱ" : "▶"}<span>{simulationPlaying ? "Pausar" : "Reanudar"}</span></button></div>
    </div>
    <div className="orbital-live-layout"><div className="orbital-scene">
      <div className="orbit-scene-caption"><span><i/>ORBITAL TRACK · 2D</span><span>T+ {simulationHours.toFixed(1)} H / {horizonHours} H</span></div>
      <svg className="orbital-trajectory-svg" viewBox="0 0 820 500" role="img" aria-label={isPrediction ? `Comparación de órbitas; cambio estimado de semieje ${estimatedDelta.toFixed(2)} kilómetros, horizonte ${horizonHours} horas` : `Vista previa de la órbita ingresada, altitud ${altitude.toFixed(1)} kilómetros`}>
      <defs>
        <radialGradient id="earth-fill" cx="30%" cy="26%"><stop offset="0" stopColor="#5cabc0"/><stop offset=".42" stopColor="#286989"/><stop offset=".78" stopColor="#174362"/><stop offset="1" stopColor="#07182a"/></radialGradient>
        <radialGradient id="earth-glow"><stop offset=".68" stopColor="#39b3d0" stopOpacity="0"/><stop offset=".88" stopColor="#39b3d0" stopOpacity=".08"/><stop offset="1" stopColor="#39b3d0" stopOpacity=".36"/></radialGradient>
        <linearGradient id="earth-night" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#04101d" stopOpacity="0"/><stop offset="1" stopColor="#020813" stopOpacity=".8"/></linearGradient>
        <linearGradient id="satellite-trail" x1="0" x2="1"><stop stopColor="#d9ff8a" stopOpacity=".08"/><stop offset="1" stopColor="#f3ffb5"/></linearGradient>
        <filter id="orbit-trail-glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3" result="blur"/><feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
        <clipPath id="earth-clip"><circle cx="410" cy={SCENE_CENTER_Y} r={earthRadius}/></clipPath>
      </defs>
      <rect width="820" height="500" rx="18" fill="#071522"/>
      {Array.from({ length: 36 }, (_, index) => {
        const x = (index * 137 + 41) % 800 + 10;
        const y = (index * 83 + 29) % 480 + 10;
        return <circle key={index} cx={x} cy={y} r={index % 5 === 0 ? 1.6 : 1} fill="#b7d5e0" opacity={index % 3 === 0 ? .7 : .32}/>;
      })}
      <g className="orbit-scene-grid" aria-hidden="true"><path d={`M410 ${SCENE_CENTER_Y - 196}V${SCENE_CENTER_Y + 196}M214 ${SCENE_CENTER_Y}H606`}/><circle cx="410" cy={SCENE_CENTER_Y} r="226"/><circle cx="410" cy={SCENE_CENTER_Y} r="238"/></g>
      <circle cx="410" cy={SCENE_CENTER_Y} r={earthRadius + 16} fill="url(#earth-glow)"/>
      {currentOrbit.back.map((path, index) => <path key={`current-back-${index}`} d={path} fill="none" stroke="#668b99" strokeWidth="2.5" strokeDasharray="7 6" opacity=".58"/>)}
      {isPrediction && predictedOrbit.back.map((path, index) => <path key={`predicted-back-${index}`} d={path} fill="none" stroke="#809b4f" strokeWidth="3" strokeDasharray="6 6" opacity=".55"/>)}
      {recentTrail.back.map((path, index) => <path key={`trail-back-${index}`} d={path} fill="none" stroke="url(#satellite-trail)" strokeWidth="6" strokeDasharray="5 4" opacity=".5" strokeLinecap="round"/>)}
      <circle cx="410" cy={SCENE_CENTER_Y} r={earthRadius} fill="url(#earth-fill)" stroke="#78bed1" strokeWidth="1.3"/>
      <g clipPath="url(#earth-clip)" fill="none" stroke="#79c7cb" strokeWidth="1" opacity=".28">
        <ellipse cx="410" cy={SCENE_CENTER_Y} rx={earthRadius * .42} ry={earthRadius}/><ellipse cx="410" cy={SCENE_CENTER_Y} rx={earthRadius * .78} ry={earthRadius}/>
        <ellipse cx="410" cy={SCENE_CENTER_Y} rx={earthRadius} ry={earthRadius * .36}/><ellipse cx="410" cy={SCENE_CENTER_Y} rx={earthRadius} ry={earthRadius * .72}/>
        <path d={`M ${410 - earthRadius} ${SCENE_CENTER_Y} Q 410 ${SCENE_CENTER_Y - earthRadius * .2} ${410 + earthRadius} ${SCENE_CENTER_Y}`}/>
      </g>
      <circle cx="410" cy={SCENE_CENTER_Y} r={earthRadius} fill="url(#earth-night)" pointerEvents="none"/>
      {currentOrbit.front.map((path, index) => <path key={`current-front-${index}`} d={path} fill="none" stroke="#9fe9fa" strokeWidth="3.5" strokeDasharray="9 5" strokeLinecap="round"/>)}
      {isPrediction && predictedOrbit.front.map((path, index) => <path key={`predicted-front-${index}`} d={path} fill="none" stroke="#c5f26d" strokeWidth="4.5" strokeLinecap="round"/>)}
      {recentTrail.front.map((path, index) => <path key={`trail-front-${index}`} d={path} fill="none" stroke="url(#satellite-trail)" strokeWidth="7" strokeLinecap="round" filter="url(#orbit-trail-glow)"/>)}
      <g className="orbit-final-label"><circle cx={finalPoint.x} cy={finalPoint.y} r="10"/><path d={`M ${finalPoint.x - 15} ${finalPoint.y} H ${finalPoint.x + 15} M ${finalPoint.x} ${finalPoint.y - 15} V ${finalPoint.y + 15}`}/><text x={Math.min(finalPoint.x + 18, 735)} y={Math.max(finalPoint.y - 15, 79)}>FIN</text></g>
      {livePoint.depth < 0 ? <BehindPlanetMarker point={livePoint}/> : <SatelliteMarker point={livePoint}/>}</svg>
      <div className="orbit-timeline" aria-label="Progreso de la trayectoria">
        <span>T+ 0 H</span><div className="orbit-timeline-track" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(simulationProgress * 100)}>
          <i className="orbit-timeline-base"/><i className="orbit-timeline-progress" style={{ width: `${simulationProgress * 100}%` }}/>
          {[0, .25, .5, .75, 1].map((point) => <i key={point} className={`orbit-timeline-stop${point === 0 ? " is-start" : ""}`} style={{ left: `${point * 100}%` }}/>) }
        </div><span>T+ {horizonHours} H</span>
      </div>
    </div>
      <aside className="orbital-telemetry" aria-label="Telemetría orbital actual">
        <div className="telemetry-header"><span className="telemetry-live-dot"/><div><strong>TELEMETRÍA EN VIVO</strong><small>Simulación acelerada · 3 min = {horizonHours} h</small></div></div>
        <div className="telemetry-primary"><span>Altitud actual simulada</span><strong>{telemetry.altitude.toFixed(2)} km</strong></div>
        <div className="telemetry-primary"><span>Velocidad orbital</span><strong>{telemetry.speed.toFixed(3)} km/s</strong></div>
        <dl>
          <TelemetryRow label="Tiempo simulado" value={`${simulationHours.toFixed(2)} / ${horizonHours} h`}/>
          <TelemetryRow label="Visibilidad" value={livePoint.depth < 0 ? "Detrás del planeta" : "Visible en la órbita"}/>
          <TelemetryRow label="Fase orbital" value={`${degrees360(trueAnomaly).toFixed(1)}°`}/>
          <TelemetryRow label="Semieje actual" value={`${liveAxis.toFixed(2)} km`}/>
          <TelemetryRow label="Velocidad radial" value={`${telemetry.radialVelocity.toFixed(4)} km/s`}/>
          <TelemetryRow label="Velocidad transversal" value={`${telemetry.transverseVelocity.toFixed(4)} km/s`}/>
          <TelemetryRow label="Movimiento medio" value={`${(24 / periodFromAxis(liveAxis)).toFixed(3)} rev/día`}/>
          <TelemetryRow label="Coordenada X (ECI)" value={`${telemetry.x.toFixed(1)} km`}/>
          <TelemetryRow label="Coordenada Y (ECI)" value={`${telemetry.y.toFixed(1)} km`}/>
          <TelemetryRow label="Coordenada Z (ECI)" value={`${telemetry.z.toFixed(1)} km`}/>
          <TelemetryRow label="Latitud inercial aprox." value={`${telemetry.latitude.toFixed(2)}°`}/>
          <TelemetryRow label="Longitud inercial aprox." value={`${telemetry.longitude.toFixed(2)}°`}/>
        </dl>
      </aside>
    </div>
    {isPrediction && predictedPerigeeAltitude <= 0 && <p className="trajectory-risk-note" role="alert"><strong>Intersección geométrica:</strong> con el semieje estimado y la excentricidad de entrada, el perigeo calculado cae dentro del radio terrestre. Es una alerta ilustrativa derivada; no equivale a un análisis de reentrada.</p>}
    <div className="orbital-trajectory-facts">
      <div><span>Altitud inicial</span><strong>{altitude.toFixed(1)} km</strong></div>
      <div><span>Semieje mayor {isPrediction ? "estimado" : "de entrada"}</span><strong>{isPrediction ? `${formatSigned(estimatedDelta)} km` : `${currentAxis.toFixed(1)} km`}</strong></div>
      <div><span>Altitud al final del horizonte</span><strong>{rows[rows.length - 1].altitude.toFixed(1)} km</strong></div>
      <div><span>Período orbital aproximado</span><strong>{orbitalPeriodHours ? `${orbitalPeriodHours.toFixed(2)} h` : "—"}</strong></div>
      <div><span>Inclinación</span><strong>{finiteOr(features.inclination_deg, 0).toFixed(1)}°</strong></div>
      <div><span>Excentricidad</span><strong>{eccentricity.toFixed(5)}</strong></div>
    </div>
    {isPrediction ? <div className="orbital-derived-charts">
      <TrajectoryLineChart title="Cambio de altitud orbital característica" subtitle="Cambio del semieje mayor desde el valor inicial. La curva interpola hasta el resultado del modelo." unit="km" values={CHECKPOINTS.map((fraction) => ({ time: horizonHours * fraction, value: altitude + (deltaA ?? 0) * fraction }))} color="#c5f26d"/>
      <TrajectoryBandChart title="Perigeo y apogeo estimados" subtitle="Límites de altitud derivados del semieje y la excentricidad ingresada; esta no es predicha por el modelo." horizonHours={horizonHours} initialAxis={currentAxis} deltaA={deltaA ?? 0} eccentricity={eccentricity}/>
      <TrajectoryLineChart title="Variación del período orbital" subtitle="Período kepleriano derivado del semieje mayor estimado; no es una salida independiente de la RNA." unit="h" values={CHECKPOINTS.map((fraction) => ({ time: horizonHours * fraction, value: periodFromAxis(currentAxis + estimatedDelta * fraction) }))} color="#62c4dd"/>
      <TrajectoryLineChart title="Movimiento medio estimado" subtitle="Vueltas por día derivadas del período kepleriano para cada semieje interpolado." unit="rev/día" values={CHECKPOINTS.map((fraction) => ({ time: horizonHours * fraction, value: 24 / periodFromAxis(currentAxis + estimatedDelta * fraction) }))} color="#d49aff"/>
    </div> : <p className="trajectory-waiting-note">Las gráficas de cambio de altitud, perigeo, apogeo y período aparecerán después de calcular la predicción.</p>}
    <section className="trajectory-elements-section" aria-labelledby="trajectory-elements-title">
      <div><h3 id="trajectory-elements-title">Elementos orbitales de entrada y estimados</h3><p>Solo el cambio del semieje mayor proviene de la RNA; los demás elementos se mantienen como datos de entrada.</p></div>
      <div className="trajectory-table-scroll"><table><thead><tr><th>Elemento</th><th>Entrada</th><th>Al final del horizonte</th><th>Origen</th></tr></thead><tbody>
        <tr><th scope="row">Semieje mayor</th><td>{currentAxis.toFixed(2)} km</td><td>{isPrediction ? `${predictedAxis.toFixed(2)} km` : "Pendiente"}</td><td>{isPrediction ? "RNA" : "Altitud ingresada"}</td></tr>
        <tr><th scope="row">Altitud característica (a − R⊕)</th><td>{altitude.toFixed(2)} km</td><td>{isPrediction ? `${(altitude + estimatedDelta).toFixed(2)} km` : "Pendiente"}</td><td>{isPrediction ? "RNA, cambio Δa" : "Altitud ingresada"}</td></tr>
        <tr><th scope="row">Excentricidad</th><td>{eccentricity.toFixed(5)}</td><td>{eccentricity.toFixed(5)}</td><td>Entrada, constante</td></tr>
        <tr><th scope="row">Inclinación</th><td>{finiteOr(features.inclination_deg, 0).toFixed(2)}°</td><td>{finiteOr(features.inclination_deg, 0).toFixed(2)}°</td><td>Entrada, constante</td></tr>
        <tr><th scope="row">RAAN</th><td>{finiteOr(features.raan_deg, 0).toFixed(2)}°</td><td>{finiteOr(features.raan_deg, 0).toFixed(2)}°</td><td>Entrada, constante</td></tr>
        <tr><th scope="row">Período orbital (aprox.)</th><td>{periodFromAxis(currentAxis).toFixed(2)} h</td><td>{periodFromAxis(predictedAxis).toFixed(2)} h</td><td>Derivado de Kepler</td></tr>
        <tr><th scope="row">Movimiento medio</th><td>{finiteOr(features.mean_motion_rev_per_day, 0).toFixed(3)} rev/día</td><td>{isPrediction ? `${(24 / periodFromAxis(predictedAxis)).toFixed(3)} rev/día` : "Pendiente"}</td><td>{isPrediction ? "Derivado de Kepler" : "Entrada"}</td></tr>
      </tbody></table></div>
    </section>
    <section className="trajectory-table-section" aria-labelledby="trajectory-table-title">
      <div><h3 id="trajectory-table-title">Puntos de referencia de la trayectoria</h3><p>{isPrediction ? "Estimación interpolada entre la órbita de entrada y el cambio de semieje calculado." : "Valores orbitales derivados de los parámetros actuales. La predicción del modelo se añadirá al calcularla."}</p></div>
      <div className="trajectory-table-scroll"><table><thead><tr><th>Tiempo</th><th>Fase orbital</th><th>Semieje mayor</th><th>Altitud estimada</th><th>Vueltas desde inicio</th></tr></thead>
        <tbody>{rows.map((row) => <tr key={row.time}><th scope="row">{row.time.toFixed(row.time % 1 ? 1 : 0)} h</th><td>{row.angle.toFixed(1)}°</td><td>{row.axis.toFixed(2)} km</td><td>{row.altitude.toFixed(2)} km</td><td>{(meanMotion * row.time / 24).toFixed(3)}</td></tr>)}</tbody>
      </table></div>
    </section>
    <p className="classroom-note">Visualización simplificada: usa la inclinación, RAAN, excentricidad y movimiento medio ingresados. Los puntos intermedios interpolan linealmente el cambio de semieje; no sustituyen una propagación orbital precisa ni una predicción operacional.</p>
  </section>;
}

function orbitSegments(axis: number, eccentricity: number, inclination: number, raan: number, scale: number) {
  const points = Array.from({ length: 361 }, (_, index) => projectOrbitPoint(axis, eccentricity, inclination, raan, index * Math.PI / 180, scale));
  const front: string[] = [], back: string[] = [];
  let segment = [points[0]], isFront = points[0].depth >= 0;
  for (const point of points.slice(1)) {
    const nextFront = point.depth >= 0;
    if (nextFront !== isFront) {
      if (segment.length > 1) (isFront ? front : back).push(pathFromPoints(segment));
      segment = [segment[segment.length - 1], point]; isFront = nextFront;
    } else segment.push(point);
  }
  if (segment.length > 1) (isFront ? front : back).push(pathFromPoints(segment));
  return { front, back };
}

function orbitArcSegments(axis: number, eccentricity: number, inclination: number, raan: number, start: number, end: number, scale: number) {
  const points = Array.from({ length: 25 }, (_, index) => projectOrbitPoint(
    axis, eccentricity, inclination, raan, start + (end - start) * index / 24, scale,
  ));
  const front: string[] = [], back: string[] = [];
  let segment = [points[0]], isFront = points[0].depth >= 0;
  for (const point of points.slice(1)) {
    const nextFront = point.depth >= 0;
    if (nextFront !== isFront) {
      if (segment.length > 1) (isFront ? front : back).push(pathFromPoints(segment));
      segment = [segment[segment.length - 1], point]; isFront = nextFront;
    } else segment.push(point);
  }
  if (segment.length > 1) (isFront ? front : back).push(pathFromPoints(segment));
  return { front, back };
}

function pathFromPoints(points: { x: number; y: number }[]) {
  return points.map((point, index) => `${index ? "L" : "M"} ${point.x.toFixed(2)} ${point.y.toFixed(2)}`).join(" ");
}

function projectOrbitPoint(axis: number, eccentricity: number, inclination: number, raan: number, anomaly: number, scale: number) {
  const radius = axis * (1 - eccentricity ** 2) / (1 + eccentricity * Math.cos(anomaly));
  const xOrbital = radius * Math.cos(anomaly), yOrbital = radius * Math.sin(anomaly);
  const x = Math.cos(raan) * xOrbital - Math.sin(raan) * Math.cos(inclination) * yOrbital;
  const y = Math.sin(raan) * xOrbital + Math.cos(raan) * Math.cos(inclination) * yOrbital;
  const z = Math.sin(inclination) * yOrbital;
  return { x: 410 + (x * .92 + y * .25) * scale, y: SCENE_CENTER_Y - (z * .78 - y * .12) * scale, depth: -.26 * x + .96 * y + .15 * z };
}

function finiteOr(value: number | undefined, fallback: number) { return typeof value === "number" && Number.isFinite(value) ? value : fallback; }
function degrees(value: number) { return value * Math.PI / 180; }
function degrees360(value: number) { return ((value * 180 / Math.PI) % 360 + 360) % 360; }
function formatSigned(value: number) { return `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value).toFixed(2)}`; }
function periodFromAxis(axisKm: number) { return 2 * Math.PI * Math.sqrt((axisKm ** 3) / 398600.4418) / 3600; }

function orbitTelemetry(axis: number, eccentricity: number, inclination: number, raan: number, anomaly: number) {
  const radius = axis * (1 - eccentricity ** 2) / (1 + eccentricity * Math.cos(anomaly));
  const h = Math.sqrt(398600.4418 * axis * (1 - eccentricity ** 2));
  const radialVelocity = 398600.4418 / h * eccentricity * Math.sin(anomaly);
  const transverseVelocity = 398600.4418 / h * (1 + eccentricity * Math.cos(anomaly));
  const xOrbital = radius * Math.cos(anomaly), yOrbital = radius * Math.sin(anomaly);
  const x = Math.cos(raan) * xOrbital - Math.sin(raan) * Math.cos(inclination) * yOrbital;
  const y = Math.sin(raan) * xOrbital + Math.cos(raan) * Math.cos(inclination) * yOrbital;
  const z = Math.sin(inclination) * yOrbital;
  return {
    altitude: radius - EARTH_RADIUS_KM, speed: Math.hypot(radialVelocity, transverseVelocity), radialVelocity, transverseVelocity,
    x, y, z, latitude: Math.atan2(z, Math.hypot(x, y)) * 180 / Math.PI, longitude: Math.atan2(y, x) * 180 / Math.PI,
  };
}

function SatelliteMarker({ point }: { point: { x: number; y: number } }) {
  return <g transform={`translate(${point.x} ${point.y}) rotate(-35)`} aria-hidden="true">
    <circle r="12" fill="#d7ff79" fillOpacity=".16" stroke="#d7ff79" strokeWidth="1.5"/>
    <path d="M 0 -12 L 6 7 L 0 4 L -6 7 Z" fill="#e6ff9c" stroke="#071522" strokeWidth="1.5"/>
    <circle r="3" fill="#fff"/>
  </g>;
}

function BehindPlanetMarker({ point }: { point: { x: number; y: number } }) {
  return <g className="behind-planet-marker" transform={`translate(${point.x} ${point.y})`} aria-hidden="true">
    <circle r="13" fill="#071522" fillOpacity=".7" stroke="#6ed4e8" strokeWidth="2" strokeDasharray="3 4"/>
    <circle r="4" fill="#a8f1ff" fillOpacity=".75"/>
    <path d="M -19 0 H -9 M 9 0 H 19 M 0 -19 V -9 M 0 9 V 19" stroke="#a8f1ff" strokeWidth="1.5"/>
    <rect x="15" y="-29" width="78" height="21" rx="5" fill="#092331" stroke="#4bb7cc"/>
    <text x="54" y="-14" textAnchor="middle" fill="#ccf7ff" fontSize="11" fontFamily="ui-monospace, monospace">TRAS TIERRA</text>
  </g>;
}

function TelemetryRow({ label, value }: { label: string; value: string }) {
  return <div><dt>{label}</dt><dd>{value}</dd></div>;
}

function TrajectoryLineChart({ title, subtitle, unit, values, color }: { title: string; subtitle: string; unit: string; values: { time: number; value: number }[]; color: string }) {
  const width = 760, height = 260, left = 74, right = 24, top = 24, bottom = 43;
  const min = Math.min(...values.map((point) => point.value)), max = Math.max(...values.map((point) => point.value));
  const padding = Math.max((max - min) * .25, Math.abs(max) * .002, .02), low = min - padding, high = max + padding;
  const x = (index: number) => left + index / Math.max(values.length - 1, 1) * (width - left - right);
  const y = (value: number) => top + (high - value) / (high - low) * (height - top - bottom);
  const points = values.map((point, index) => `${x(index)},${y(point.value)}`).join(" ");
  return <article className="trajectory-chart-card"><h3>{title}</h3><p>{subtitle}</p><svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${title}: ${values[0].value.toFixed(2)} a ${values[values.length - 1].value.toFixed(2)} ${unit}`}>
    {[0, 1, 2, 3].map((tick) => { const value = high - (high - low) * tick / 3; const yy = y(value); return <g key={tick}><line x1={left} x2={width - right} y1={yy} y2={yy} className="trajectory-grid-line"/><text x={left - 9} y={yy + 5} textAnchor="end" className="trajectory-axis-label">{value.toFixed(2)}</text></g>; })}
    <line x1={left} x2={width - right} y1={height - bottom} y2={height - bottom} className="trajectory-axis-line"/><polyline points={points} fill="none" stroke={color} strokeWidth="4" strokeLinejoin="round" strokeLinecap="round"/>
    {values.map((point, index) => <g key={point.time}><circle cx={x(index)} cy={y(point.value)} r="5" fill={color}/><text x={x(index)} y={height - 14} textAnchor="middle" className="trajectory-axis-label">{point.time.toFixed(point.time % 1 ? 1 : 0)}h</text></g>)}
  </svg></article>;
}

function TrajectoryBandChart({ title, subtitle, horizonHours, initialAxis, deltaA, eccentricity }: { title: string; subtitle: string; horizonHours: number; initialAxis: number; deltaA: number; eccentricity: number }) {
  const series = CHECKPOINTS.map((fraction) => ({
    time: horizonHours * fraction,
    perigee: initialAxis + deltaA * fraction * (1 - eccentricity) - EARTH_RADIUS_KM,
    apogee: initialAxis + deltaA * fraction * (1 + eccentricity) - EARTH_RADIUS_KM,
  }));
  const width = 760, height = 260, left = 74, right = 24, top = 24, bottom = 43;
  const min = Math.min(...series.flatMap((point) => [point.perigee, point.apogee])), max = Math.max(...series.flatMap((point) => [point.perigee, point.apogee]));
  const padding = Math.max((max - min) * .25, Math.abs(max) * .002, .02), low = min - padding, high = max + padding;
  const x = (index: number) => left + index / Math.max(series.length - 1, 1) * (width - left - right);
  const y = (value: number) => top + (high - value) / (high - low) * (height - top - bottom);
  return <article className="trajectory-chart-card"><h3>{title}</h3><p>{subtitle}</p><div className="trajectory-chart-legend"><span><i className="perigee-line"/>Perigeo</span><span><i className="apogee-line"/>Apogeo</span></div><svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${title}: perigeo ${series[0].perigee.toFixed(2)} a ${series[series.length - 1].perigee.toFixed(2)} kilómetros, apogeo ${series[0].apogee.toFixed(2)} a ${series[series.length - 1].apogee.toFixed(2)} kilómetros`}>
    {[0, 1, 2, 3].map((tick) => { const value = high - (high - low) * tick / 3; const yy = y(value); return <g key={tick}><line x1={left} x2={width - right} y1={yy} y2={yy} className="trajectory-grid-line"/><text x={left - 9} y={yy + 5} textAnchor="end" className="trajectory-axis-label">{value.toFixed(1)}</text></g>; })}
    <line x1={left} x2={width - right} y1={height - bottom} y2={height - bottom} className="trajectory-axis-line"/>
    {(["perigee", "apogee"] as const).map((key) => <g key={key}><polyline points={series.map((point, index) => `${x(index)},${y(point[key])}`).join(" ")} fill="none" stroke={key === "perigee" ? "#ffad78" : "#62c4dd"} strokeWidth="4" strokeLinejoin="round"/>{series.map((point, index) => <circle key={point.time} cx={x(index)} cy={y(point[key])} r="4.5" fill={key === "perigee" ? "#ffad78" : "#62c4dd"}/>)}</g>)}
    {series.map((point, index) => <text key={`time-${point.time}`} x={x(index)} y={height - 14} textAnchor="middle" className="trajectory-axis-label">{point.time.toFixed(point.time % 1 ? 1 : 0)}h</text>)}
  </svg></article>;
}
