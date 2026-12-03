import { inject, Injectable } from '@angular/core';
import { AppError } from '@core/errors/app-error';
import { aBarras, aKpis, Barra, Kpi, Metricas, nombreArchivoExportacion } from '@analitica/domain/indicadores';

export interface FiltroMetricas { desde: string; hasta: string; estilistaId: string | null; }

/** Puerto de lectura de métricas. */
export abstract class MetricasRepository {
  abstract resumen(f: FiltroMetricas): Promise<Metricas>;
  abstract exportar(f: FiltroMetricas): Promise<Blob>;
}

export interface Indicadores {
  kpis: Kpi[];
  origenes: Barra[];
  modos: Barra[];
  topLooks: { nombre: string; veces: number }[];
  promedioLooks: number | null;
  simulaciones: number;
}

@Injectable({ providedIn: 'root' })
export class IndicadoresService {
  private readonly repo = inject(MetricasRepository);

  async obtener(f: FiltroMetricas): Promise<Indicadores> {
    const m = await this.repo.resumen(f);
    return {
      kpis: aKpis(m),
      origenes: aBarras(m.simulaciones.por_origen),
      modos: aBarras(m.simulaciones.por_modo),
      topLooks: m.looks_mas_elegidos,
      promedioLooks: m.simulaciones.promedio_por_consulta,
      simulaciones: m.latencia.simulaciones,
    };
  }

  /** Trazabilidad del periodo en Excel: qué se probó, qué se eligió, cuánto tardó y la satisfacción. */
  async exportar(f: FiltroMetricas): Promise<{ archivo: Blob; nombre: string }> {
    if (!f.desde || !f.hasta) throw new AppError('Elige el periodo a exportar.');
    if (f.hasta < f.desde) throw new AppError('La fecha final debe ser posterior a la inicial.');
    return { archivo: await this.repo.exportar(f), nombre: nombreArchivoExportacion(f.desde, f.hasta) };
  }
}
