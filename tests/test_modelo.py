"""Verificación del modelo (sección "Verificación" de SPEC_SIMULACION.md).

Ejecutar desde la carpeta simulacion:  python -m unittest -v
"""
import math
import random
import statistics
import unittest

from autoescalado.modelo import (
    TRAFICOS, Parametros, Simulacion, cuantizar, lp, pcs, poisson, ppm, rho_max, s_maximo,
)


def deterministico(**kw):
    """Caso sin ruido de llegadas ni de medición, TA fijo."""
    base = dict(ruido_llegadas=False, ruido_medicion=False, ta_modo="fijo", ta_fijo=2)
    base.update(kw)
    return Parametros(**base)


class TestColas(unittest.TestCase):
    def test_rho_max_base(self):
        self.assertAlmostEqual(rho_max(0.100, 1.0, 0.99), 0.5395, places=4)

    def test_pcs_y_lp_rho_05(self):
        self.assertAlmostEqual(pcs(0.5, 0.100, 1.0), 0.9933, places=4)
        self.assertAlmostEqual(lp(0.5, 0.100), 0.200, places=12)   # 200 ms

    def test_rho_max_otros_S(self):
        esperado = {0.050: 0.770, 0.060: 0.724, 0.080: 0.632, 0.150: 0.309}
        for S, rm in esperado.items():
            self.assertAlmostEqual(rho_max(S, 1.0, 0.99), rm, places=3, msg=f"S={S}")

    def test_rho_max_no_positivo_desde_217ms(self):
        limite = 1.0 / math.log(100)          # ≈ 0,2171 s
        self.assertAlmostEqual(limite, 0.217, places=3)
        self.assertLessEqual(rho_max(0.218, 1.0, 0.99), 0.0)
        self.assertGreater(rho_max(0.216, 1.0, 0.99), 0.0)

    def test_objetivo_inalcanzable(self):
        self.assertAlmostEqual(s_maximo(1.0, 0.99), 0.2171, places=4)
        self.assertTrue(Simulacion(Parametros(S=0.216)).objetivo_alcanzable)
        self.assertFalse(Simulacion(Parametros(S=0.300)).objetivo_alcanzable)

    def test_pcs_S150(self):
        # El entregable dice 92 %; la fórmula da ≈ 96,4 %. Se reporta la discrepancia,
        # no se ajusta el código (ver SIMULACION.md).
        self.assertAlmostEqual(pcs(0.5, 0.150, 1.0), 0.964, places=3)

    def test_saturado(self):
        self.assertEqual(pcs(1.0, 0.1, 1.0), 0.0)
        self.assertTrue(math.isinf(lp(1.2, 0.1)))

    def test_ppm(self):
        self.assertAlmostEqual(ppm(0.100), 600.0)


class TestAuxiliares(unittest.TestCase):
    def test_cuantizacion(self):
        self.assertEqual(cuantizar(0.8), 0)
        self.assertEqual(cuantizar(1.5), 1)
        self.assertEqual(cuantizar(10.99), 10)

    def test_poisson_media_y_varianza(self):
        rng = random.Random(7)
        for lam in (3.0, 50.0, 3000.0):
            xs = [poisson(lam, rng) for _ in range(20000)]
            media, var = statistics.fmean(xs), statistics.pvariance(xs)
            self.assertAlmostEqual(media / lam, 1.0, delta=0.02, msg=f"lam={lam}")
            self.assertAlmostEqual(var / lam, 1.0, delta=0.06, msg=f"lam={lam}")


class TestLazo(unittest.TestCase):
    def test_arranque_sin_salto(self):
        sim = Simulacion(deterministico(N0=10))
        fila = sim.paso()
        self.assertAlmostEqual(fila["u"], 10.0)

    def test_converge_a_SP_carga_constante(self):
        # C0 = 3000 sol/min -> con 10 instancias y = 50 % = SP. Arranca lejos (N0 = 6 y 16).
        for N0 in (6, 16):
            sim = Simulacion(deterministico(N0=N0, C0=3000.0)).correr(300)
            ys = sim.historial["y"][-60:]
            Ns = sim.historial["N"][-60:]
            self.assertEqual(set(Ns), {10}, msg=f"N0={N0}: N no se estabilizó")
            for y in ys:
                self.assertAlmostEqual(y, 50.0, delta=1e-9)

    def test_converge_con_TA_aleatorio(self):
        sim = Simulacion(deterministico(N0=6, ta_modo="uniforme")).correr(300)
        self.assertEqual(set(sim.historial["N"][-60:]), {10})

    def test_tipos_de_trafico(self):
        # Bajo / Medio / Alto: con y = 50 % hacen falta 4 / 10 / 30 instancias.
        for trafico, N_esperado in (("Bajo", 4), ("Medio", 10), ("Alto", 30)):
            self.assertAlmostEqual(TRAFICOS[trafico] * 0.1 / 60 / N_esperado, 0.5)
            sim = Simulacion(deterministico(trafico=trafico)).correr(400)
            self.assertEqual(set(sim.historial["N"][-60:]), {N_esperado}, msg=trafico)
            sim = Simulacion(Parametros(trafico=trafico)).correr(400)   # con ruido
            ys = sim.historial["y"][-200:]
            self.assertAlmostEqual(statistics.fmean(ys), 50.0, delta=3.0, msg=trafico)

    def test_converge_sin_cuantizacion_exacta(self):
        # Si ningún N entero da exactamente SP, y queda a un escalón de cuantización.
        sim = Simulacion(deterministico(C0=3100.0)).correr(400)
        paso_cuant = 50.0 / 10           # ≈ y/N
        for y in sim.historial["y"][-60:]:
            self.assertLess(abs(y - 50.0), paso_cuant)

    def test_retardo_y_TA(self):
        # Escalón grande en k=5: la decisión de k=5 rige en k = 5 + 1 + TA = 8 (TA = 2).
        sim = Simulacion(deterministico(Kp=0.3, Ki=0.03))
        sim.correr(5)
        sim.disparar_escalon(3000, 50)
        sim.correr(10)
        N = sim.historial["N"]
        self.assertEqual(N[7], 10)
        self.assertGreater(N[8], 10)
        self.assertEqual(sim.historial["TA"][5], 2)

    def test_scale_in_asimetrico(self):
        par = deterministico(N0=20, max_apagar=1, enfriamiento_scale_in=5)
        sim = Simulacion(par).correr(60)
        N = sim.historial["N"]
        bajas = [N[i - 1] - N[i] for i in range(1, len(N)) if N[i] < N[i - 1]]
        self.assertTrue(bajas and max(bajas) == 1)
        indices = [i for i in range(1, len(N)) if N[i] < N[i - 1]]
        self.assertTrue(all(b - a >= 5 for a, b in zip(indices, indices[1:])))

    def test_Ne_acotado(self):
        sim = Simulacion(Parametros(R=14, Nmin=3, semilla=3))
        for k in range(600):
            if k == 50:
                sim.disparar_escalon(6000, 80)
            if k == 200:
                sim.disparar_escalon(-2900, 150)
            if k == 400:
                sim.disparar_impulso(20000)
            sim.paso()
        for Ne in sim.historial["Ne"]:
            self.assertTrue(3 <= Ne <= 14)
        self.assertTrue(all(N >= 3 for N in sim.historial["N"]))


class TestAntiWindup(unittest.TestCase):
    """R(k) bajo + escalón grande: sin anti-windup AI crece y el scale-in se demora."""

    FIN_ESCALON = 90

    def correr(self, anti_windup):
        sim = Simulacion(deterministico(R=12, anti_windup=anti_windup))
        sim.correr(30)
        sim.disparar_escalon(3000, self.FIN_ESCALON - 30)
        sim.correr(200)
        return sim

    def demora_scale_in(self, sim):
        N = sim.historial["N"]
        for k in range(self.FIN_ESCALON, len(N)):
            if N[k] < 12:
                return k - self.FIN_ESCALON
        return math.inf

    def test_llega_al_maximo_sin_quedar_congelado(self):
        # Regresión: el salto de un paso del integrador cruzaba R y, al descartarlo,
        # el controlador quedaba pidiendo menos que R con la CPU al 100 %.
        sim = Simulacion(deterministico(R=12))
        sim.correr(10)
        sim.disparar_escalon(5000, 40)
        sim.correr(20)
        self.assertEqual(sim.historial["N"][-1], 12)
        self.assertEqual(sim.historial["Ne"][-1], 12)

    def test_windup(self):
        con = self.correr(True)
        sin = self.correr(False)
        ai_con = max(con.historial["AI"][30:self.FIN_ESCALON])
        ai_sin = max(sin.historial["AI"][30:self.FIN_ESCALON])
        self.assertGreater(ai_sin, 3 * ai_con)
        d_con, d_sin = self.demora_scale_in(con), self.demora_scale_in(sin)
        self.assertLess(d_con, 10)
        self.assertGreater(d_sin, 3 * d_con + 10)
        # Con anti-windup la integración se suspendió durante la saturación.
        self.assertIn(0, con.historial["integra"][30:self.FIN_ESCALON])
        self.assertNotIn(0, sin.historial["integra"])


class TestAntiWindupAsimetria(unittest.TestCase):
    """La asimetría de scale-in frena el apagado: el integrador no debe seguir bajando."""

    def correr(self, semilla):
        sim = Simulacion(Parametros(semilla=semilla))
        sim.correr(30)
        sim.disparar_escalon(3000, 60)          # Medio: de 10 a 20 instancias y vuelta
        sim.correr(200)
        return sim

    def test_no_apaga_de_mas_despues_de_un_pico(self):
        for semilla in (1, 2, 3):
            h = self.correr(semilla).historial
            self.assertGreaterEqual(min(h["N"][90:]), 9, msg=f"semilla {semilla}")
            self.assertLess(max(h["y"][120:]), 60, msg=f"semilla {semilla}")
            # u(k) acompaña a las instancias reales en lugar de caer muy por debajo
            self.assertGreater(min(h["u"][90:]), 8, msg=f"semilla {semilla}")

    def test_integracion_suspendida_mientras_baja(self):
        h = self.correr(1).historial
        self.assertIn(0, h["integra"][90:150])


class TestFalla(unittest.TestCase):
    def test_boton_lleva_a_falla_permanente(self):
        sim = Simulacion(Parametros(R=40, minutos_falla=15))
        sim.correr(30)
        sim.disparar_falla()
        sim.correr(120)
        h = sim.historial
        self.assertTrue(sim.falla)
        self.assertGreaterEqual(sim.k_falla, 30 + 15)
        # + lo que tarda el PI en pedir el máximo (de 10 a 40 instancias)
        self.assertLess(sim.k_falla, 30 + 15 + 40)
        self.assertTrue(all(e == 2 for e in h["estado"][sim.k_falla:]))
        self.assertTrue(all(N <= 40 for N in h["N"]))
        # La demanda supera lo que procesan 40 instancias al 100 % (40 · 600 = 24.000 sol/min).
        self.assertAlmostEqual(sim.capacidad_procesamiento, 24000.0)
        self.assertAlmostEqual(sim.carga_media(sim.k), 36000.0)

    def test_falla_nunca_se_recupera(self):
        sim = Simulacion(Parametros())
        sim.correr(30)
        sim.disparar_falla()
        sim.correr(300)
        sim.actualizar(R=80)          # ni subiendo el máximo de instancias
        sim.correr(300)
        h = sim.historial
        desde = sim.k_falla
        self.assertTrue(all(e == 2 for e in h["estado"][desde:]))
        # Después de declarada la falla, la CPU está saturada y no se atiende nada a tiempo.
        self.assertTrue(all(y == 100.0 for y in h["y"][desde:]))
        self.assertTrue(all(tps == 0.0 for tps in h["TPS"][desde:]))
        self.assertEqual(h["N"][-1], 80)

    def test_falla_queda_aunque_baje_la_demanda(self):
        sim = Simulacion(deterministico(R=12, minutos_falla=10))
        sim.correr(10)
        sim.disparar_escalon(5000, 40)           # sobrecarga de 40 min > 10 min
        sim.correr(150)
        self.assertTrue(sim.falla)
        self.assertEqual(sim.historial["estado"][-1], 2)

    def test_perturbacion_pasajera_no_es_falla(self):
        sim = Simulacion(Parametros())           # Medio, R = 40
        sim.correr(30)
        sim.disparar_escalon(3000, 60)
        sim.correr(40)
        sim.disparar_impulso(6000)
        sim.correr(150)
        self.assertFalse(sim.falla)
        self.assertIn(1, sim.historial["estado"])   # estuvo perturbado
        self.assertEqual(sim.historial["estado"][-1], 0)

    def test_falla_exactamente_a_los_minutos_configurados(self):
        sim = Simulacion(deterministico(R=12, minutos_falla=15))
        sim.correr(5)
        sim.disparar_falla()
        sim.correr(80)
        h = sim.historial
        inicio = next(i for i in range(len(h["k"])) if h["Np"][i] >= 12 and h["y"][i] > 50)
        self.assertEqual(sim.k_falla, inicio + 14)


class TestVarios(unittest.TestCase):
    def test_equivalencias(self):
        sim = Simulacion(Parametros()).correr(50)
        h = sim.historial
        self.assertEqual(h["PR"], h["C"])
        self.assertEqual(h["d"], h["C"])
        self.assertEqual(h["PCU"], h["y"])
        self.assertEqual(h["CI"], h["N"])
        self.assertEqual(h["SP"], h["r"])
        for i in range(1, 50):
            self.assertEqual(h["VI"][i], h["N"][i] - h["N"][i - 1])
            self.assertAlmostEqual(h["TPR"][i], h["TPP"][i] - h["TPS"][i])
        self.assertAlmostEqual(sim.pcs_global, sum(h["TPS"]) / sum(h["TPP"]))

    def test_ruido_medicion_distingue_b_de_y(self):
        sim = Simulacion(Parametros(ruido_medicion=True, sigma_medicion=1.0)).correr(30)
        self.assertTrue(any(b != y for b, y in zip(sim.historial["b"], sim.historial["y"])))

    def test_semilla_reproducible(self):
        a = Simulacion(Parametros(semilla=42)).correr(100).historial["C"]
        b = Simulacion(Parametros(semilla=42)).correr(100).historial["C"]
        self.assertEqual(a, b)

    def test_cambio_Ki_sin_salto(self):
        sim = Simulacion(deterministico(C0=3100.0)).correr(20)
        uI_antes = sim.par.Ki * sim.AI
        sim.actualizar(Ki=0.06)
        self.assertAlmostEqual(sim.par.Ki * sim.AI, uI_antes)


if __name__ == "__main__":
    unittest.main()
