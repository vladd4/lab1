import math
import numpy as np
import matplotlib.pyplot as plt
from scipy import stats
from typing import Tuple, List

class ExponentialGenerator:
    def __init__(self, lam: float, base_seed: int = None):
        assert lam > 0
        self.lam = lam
        if base_seed is not None:
            np.random.seed(base_seed)

    def sample(self, n: int) -> np.ndarray:
        u = np.random.random(size=n)
        u = np.clip(u, 1e-15, 1 - 1e-15)
        x = -np.log(u) / self.lam
        return x


class NormalBoxMullerGenerator:
    def __init__(self, mean: float, sigma: float, base_seed: int = None):
        assert sigma > 0, "sigma must be > 0"
        self.mean = mean
        self.sigma = sigma
        if base_seed is not None:
            np.random.seed(base_seed)

    def sample(self, n: int) -> np.ndarray:
        m = (n + 1) // 2
        u1 = np.random.random(size=m)
        u2 = np.random.random(size=m)
        u1 = np.clip(u1, 1e-15, 1 - 1e-15)
        r = np.sqrt(-2.0 * np.log(u1))
        theta = 2.0 * np.pi * u2
        z0 = r * np.cos(theta)
        z1 = r * np.sin(theta)
        z = np.empty(2 * m)
        z[0::2] = z0
        z[1::2] = z1
        z = z[:n]
        x = self.mean + self.sigma * z
        return x


class LCGGenerator:
    def __init__(self, a: int = 513, c: int = 231, m: int = 2**31 - 1, seed: int = 1):
        assert 0 < a < m
        assert 0 <= c < m
        self.a = a
        self.c = c
        self.m = m
        self.state = seed % m

    def next(self) -> float:
        self.state = (self.a * self.state + self.c) % self.m
        return self.state / self.m

    def sample(self, n: int) -> np.ndarray:
        arr = np.empty(n)
        for i in range(n):
            arr[i] = self.next()
        arr = np.clip(arr, 1e-12, 1 - 1e-12)
        return arr


def sample_stats(x: np.ndarray) -> Tuple[float, float]:
    mean = float(np.mean(x))
    var = float(np.var(x, ddof=1)) 
    return mean, var

def plot_histogram(x: np.ndarray, bins: int, title: str, filename: str, density: bool = False, overlay=None):
    plt.figure(figsize=(8, 5))
    counts, edges, _ = plt.hist(x, bins=bins, alpha=0.7, edgecolor='black', density=density)
    plt.title(title)
    plt.xlabel('Value')
    plt.ylabel('Density' if density else 'Count')
    if overlay is not None:
        pdf_func, label = overlay
        xs = np.linspace(edges[0], edges[-1], 1000)
        ys = pdf_func(xs)
        plt.plot(xs, ys, label=label, linewidth=2)
        plt.legend()
    plt.tight_layout()
    plt.savefig(filename)
    plt.close()
    return counts, edges

def combine_bins_for_expected(obs_counts: np.ndarray, exp_counts: np.ndarray, min_expected: float = 5.0):
    obs = obs_counts.tolist()
    exp = exp_counts.tolist()
    new_obs = []
    new_exp = []
    i = 0
    while i < len(exp):
        cur_obs = obs[i]
        cur_exp = exp[i]
        j = i
        while cur_exp < min_expected and j + 1 < len(exp):
            j += 1
            cur_obs += obs[j]
            cur_exp += exp[j]
        new_obs.append(cur_obs)
        new_exp.append(cur_exp)
        i = j + 1
    return np.array(new_obs), np.array(new_exp)

def chi2_test_from_pdf(x: np.ndarray, pdf_cdf_func, bins: int, N: int, params: dict) -> Tuple[float, float, int]:
    counts, edges = np.histogram(x, bins=bins)
    expected = np.empty_like(counts, dtype=float)
    for i in range(len(counts)):
        a, b = edges[i], edges[i+1]
        expected[i] = N * (pdf_cdf_func(b) - pdf_cdf_func(a))
    obs_comb, exp_comb = combine_bins_for_expected(counts, expected, min_expected=5.0)
    k_prime = len(exp_comb)
    p = 0
    dof = k_prime - 1 - p
    chi2_stat = float(np.sum((obs_comb - exp_comb) ** 2 / exp_comb))
    p_value = float(stats.chi2.sf(chi2_stat, df=dof))
    return chi2_stat, p_value, dof

def chi2_test_uniform(x: np.ndarray, bins: int, N: int) -> Tuple[float, float, int]:
    def F(t):
        t = np.array(t)
        t = np.clip(t, 0.0, 1.0)
        return t
    return chi2_test_from_pdf(x, F, bins=bins, N=N, params={'dist':'uniform'})

def chi2_test_exponential(x: np.ndarray, lam: float, bins: int, N: int) -> Tuple[float, float, int]:
    def F(t):
        t = np.array(t)
        t = np.clip(t, 0.0, np.inf)
        return 1.0 - np.exp(-lam * t)
    return chi2_test_from_pdf(x, F, bins=bins, N=N, params={'dist':'exponential','lam':lam})

def chi2_test_normal(x: np.ndarray, mu: float, sigma: float, bins: int, N: int) -> Tuple[float, float, int]:
    def F(t):
        return stats.norm.cdf(t, loc=mu, scale=sigma)
    return chi2_test_from_pdf(x, F, bins=bins, N=N, params={'dist':'normal','mu':mu,'sigma':sigma})



def run_all_tests(N: int = 10000, bins: int = 20, alpha: float = 0.05):
    exp_lambdas = [0.5, 1.0, 2.0] 
    for lam in exp_lambdas:
        gen = ExponentialGenerator(lam=lam, base_seed=42)
        x = gen.sample(N)
        mean, var = sample_stats(x)
        print(f"\nExponential generator (lambda={lam}): mean={mean:.4f}, var={var:.4f}")

        pdf = lambda t: lam * np.exp(-lam * t)
        plot_histogram(x, bins=bins, title=f"Exponential (lambda={lam}) Histogram", filename=f"exp_lambda_{lam}.png", density=True, overlay=(pdf, f"pdf λ={lam}"))

        chi2_stat, p_value, dof = chi2_test_exponential(x, lam=lam, bins=bins, N=N)
        print(f"χ² stat: {chi2_stat:.4f}, df={dof}, p-value={p_value:.6f} -> {'accept' if p_value > alpha else 'reject'} H0 at α={alpha}")


    normal_params = [(0.0, 1.0), (5.0, 2.0), (-2.0, 0.5)] 
    for i, (a, s) in enumerate(normal_params):
        gen = NormalBoxMullerGenerator(mean=a, sigma=s, base_seed=123 + i)
        x = gen.sample(N)
        mean, var = sample_stats(x)
        print(f"\nNormal (a={a}, s={s}) generator: sample mean={mean:.4f}, sample var={var:.4f}")
        pdf = lambda t: stats.norm.pdf(t, loc=a, scale=s)
        plot_histogram(x, bins=bins, title=f"Normal (mu={a}, sigma={s}) Histogram", filename=f"normal_mu_{a}_sigma_{s}.png", density=True, overlay=(pdf, f"N({a},{s**2})"))
        chi2_stat, p_value, dof = chi2_test_normal(x, mu=a, sigma=s, bins=bins, N=N)
        print(f"χ² stat: {chi2_stat:.4f}, df={dof}, p-value={p_value:.6f} -> {'accept' if p_value > alpha else 'reject'} H0 at α={alpha}")


    lcg_params = [
        (513, 231, 2**31 - 1, 7),    
        (1103515245, 12345, 2**31, 1),
        (1664525, 1013904223, 2**32, 42), 
    ]
    for a, c, m, seed in lcg_params:
        gen = LCGGenerator(a=a, c=c, m=m, seed=seed)
        x = gen.sample(N)
        mean, var = sample_stats(x)
        print(f"\nLCG uniform (a={a}, c={c}, m={m}, seed={seed}): mean={mean:.6f}, var={var:.6f}")
        plot_histogram(x, bins=bins, title=f"LCG uniform a={a} c={c}", filename=f"lcg_a_{a}_c_{c}.png", density=True, overlay=(lambda t: np.ones_like(t), "Uniform(0,1) pdf"))
        chi2_stat, p_value, dof = chi2_test_uniform(x, bins=bins, N=N)
        print(f"χ² stat: {chi2_stat:.4f}, df={dof}, p-value={p_value:.6f} -> {'accept' if p_value > alpha else 'reject'} H0 at α={alpha}")

if __name__ == "__main__":
    run_all_tests(N=10000, bins=20, alpha=0.05)
