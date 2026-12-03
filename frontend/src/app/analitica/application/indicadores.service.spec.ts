import { TestBed } from '@angular/core/testing';
import { Metricas } from '@analitica/domain/indicadores';
import { FiltroMetricas, IndicadoresService, MetricasRepository } from './indicadores.service';

class RepoFalso extends MetricasRepository {
  pedidos: FiltroMetricas[] = [];
  resumen(): Promise<Metricas> { throw new Error('no usado'); }
  async exportar(f: FiltroMetricas) { this.pedidos.push(f); return new Blob(['xlsx']); }
}

describe('IndicadoresService · exportar a Excel', () => {
  let servicio: IndicadoresService;
  let repo: RepoFalso;

  beforeEach(() => {
    repo = new RepoFalso();
    TestBed.configureTestingModule({ providers: [{ provide: MetricasRepository, useValue: repo }] });
    servicio = TestBed.inject(IndicadoresService);
  });

  it('exporta con el mismo filtro de la pantalla y nombra el archivo por periodo', async () => {
    const f = { desde: '2026-11-01', hasta: '2026-11-30', estilistaId: 'abc' };
    const r = await servicio.exportar(f);
    expect(repo.pedidos).toEqual([f]);
    expect(r.nombre).toBe('lookfirst_trazabilidad_2026-11-01_a_2026-11-30.xlsx');
  });

  it('valida el periodo antes de llamar al backend', async () => {
    await expect(servicio.exportar({ desde: '2026-12-01', hasta: '2026-11-01', estilistaId: null })).rejects.toThrow('fecha final');
    await expect(servicio.exportar({ desde: '', hasta: '2026-11-01', estilistaId: null })).rejects.toThrow('periodo');
    expect(repo.pedidos).toEqual([]);
  });
});
