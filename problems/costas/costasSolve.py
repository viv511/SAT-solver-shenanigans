import numpy as np
import matplotlib.pyplot as plt
import random, time
from pysat.solvers import Minisat22

from costas import generateCostasCNF, costasProperty, x

# CONSTANTS
COSTAS_ARRAY_SIZE = 16
CORNER_BREAK = True
DIAG_BREAK = True

# (i,j) where i + j < CORNER should hold the fewest dots of all 4 corners (symm break!)
CORNER = COSTAS_ARRAY_SIZE // 1

NUM_ITERATIONS = 20
PCT_RAND = 95

TRUE_WEIGHT = 5
FALSE_WEIGHT = TRUE_WEIGHT / (COSTAS_ARRAY_SIZE - 1)

NUM_PREV_ORDERS = 6

def encodeCostas(baseOnly):
    return generateCostasCNF(COSTAS_ARRAY_SIZE, CORNER if CORNER_BREAK else 0, DIAG_BREAK, baseOnly)

def printCostasArray(model):
    # use a O for positive lit, and a . for negative lit
    # new line every COSTAS_ARRAY_SIZE literals

    for i in range(COSTAS_ARRAY_SIZE):
        for j in range(COSTAS_ARRAY_SIZE):
            if x(i, j, COSTAS_ARRAY_SIZE) in model:
                print("🟪", end="")
            else:
                print("⬜", end="")
        print()

def updateArray(model, weights):
    # i.e. -1, 2, -3, -4, 5, 6 etc
    # only the first COSTAS_ARRAY_SIZE^2 vars are cells, the rest are symmetry breaking aux vars
    model = sorted(model, key=abs)[:COSTAS_ARRAY_SIZE ** 2]
    for i in range(COSTAS_ARRAY_SIZE):
        for j in range(COSTAS_ARRAY_SIZE):
            index = x(i, j, COSTAS_ARRAY_SIZE) - 1

            lit = model[index]
            if lit > 0:
                weights[index] += TRUE_WEIGHT
            else:
                weights[index] -= FALSE_WEIGHT

    return weights

def returnWeightArray():
    return [0.0] * (COSTAS_ARRAY_SIZE ** 2)

def normal():
    cnf = encodeCostas(False)
    print(f"\nCNF has {cnf.nv} variables and {len(cnf.clauses)} clauses")

    # solver = Cadical195()
    solver = Minisat22()
    solver.append_formula(cnf.clauses)

    start = time.perf_counter()
    print("\nSolving...")
    res = solver.solve()
    print("Solved.\n")
    end = time.perf_counter()

    print(f"Time to solve: {end - start} seconds")
    if res:
        print("SAT\n")
        model = solver.get_model()

        print("——" * COSTAS_ARRAY_SIZE)
        print("Printing Costas Array:\n")
        # printCostasArray(model)
        print("——" * COSTAS_ARRAY_SIZE)
    else:
        print("UNSAT")

    return model

def findAllSolutions():
    cnf = encodeCostas(False)
    solver = Minisat22()
    solver.append_formula(cnf.clauses)

    allSatMap = [0] * (COSTAS_ARRAY_SIZE ** 2)

    solCount = 0
    while solver.solve():
        # cells only, aux vars aren't fixed by the cells so blocking them would count the same array twice
        model = [lit for lit in solver.get_model() if abs(lit) <= COSTAS_ARRAY_SIZE ** 2]
        solCount += 1

        for lit in model:
            index = abs(lit) - 1
            if lit > 0:
                allSatMap[index] += 1

        # add a negated clause to find distinct sol
        solver.add_clause([-lit for lit in model])

        if solCount % 200 == 0:
            print(f"Found {solCount} solutions so far...")

    # norm
    allSatMap = [val / solCount for val in allSatMap]

    return allSatMap

def loadOrder(m):
    return np.loadtxt(f"../../data/costas_all/Sorted_Costas_arrays_N={m}.txt", skiprows=1, dtype=int, ndmin=2)

def symmetryBroken(P, K):
    m = P.shape[1]
    i = np.arange(m)
    keep = np.ones(len(P), dtype=bool)

    if CORNER_BREAK:
        counts = [(a + b < K).sum(axis=1) for a, b in [(i, P), (m - 1 - i, P), (i, m - 1 - P), (m - 1 - i, m - 1 - P)]]
        keep &= (counts[0] <= counts[1]) & (counts[0] <= counts[2]) & (counts[0] <= counts[3])

    if DIAG_BREAK:
        diag = (P < i).sum(axis=1) - (P > i).sum(axis=1)
        keep &= (diag < 0) | ((diag == 0) & (P[:, 0] <= np.argmax(P == 0, axis=1)))

    return P[keep]

# TRUE_WEIGHT / FALSE_WEIGHT score of the known arrays of orders N - NUM_PREV_ORDERS .. N - 1, stretched onto N x N
def buildScorecard():
    N = COSTAS_ARRAY_SIZE
    scorecard = np.zeros((N, N))

    for m in range(N - NUM_PREV_ORDERS, N):
        P = loadOrder(m)
        P = symmetryBroken(P, m * CORNER // N)

        grid = np.zeros((m, m))
        np.add.at(grid, (np.arange(m), P), 1)

        # each array adds TRUE_WEIGHT to its dots and -FALSE_WEIGHT to its empty cells, averaged over the arrays
        grid = (TRUE_WEIGHT * grid - FALSE_WEIGHT * (len(P) - grid)) / len(P)

        idx = np.rint(np.arange(N) * (m - 1) / (N - 1)).astype(int)
        scorecard += grid[np.ix_(idx, idx)]
        print(f"order {m}: {len(P)} arrays")

    return (scorecard / NUM_PREV_ORDERS).flatten()

# sampled = True ==> weights came from sampleScorecard(), so show its settings instead of NUM_PREV_ORDERS
def plotAll(weights, solution, sampled=False):
    w = np.array(weights).reshape(COSTAS_ARRAY_SIZE, COSTAS_ARRAY_SIZE)
    s = np.array(solution).reshape(COSTAS_ARRAY_SIZE, COSTAS_ARRAY_SIZE)

    fig, axes = plt.subplots(1, 2, figsize=(12, 6))

    # solution, white = empty, black = dot
    axes[0].imshow(s, cmap="Greys", interpolation="nearest")
    axes[0].set_title("Costas Solution")

    # weights heatmap, white = lowest, black = highest
    im = axes[1].imshow(w, cmap="Greys", interpolation="nearest")
    axes[1].set_title("Scorecard")
    fig.colorbar(im, ax=axes[1])

    for ax in axes:
        ax.set_xticks(range(COSTAS_ARRAY_SIZE))
        ax.set_yticks(range(COSTAS_ARRAY_SIZE))

    # run settings above both plots, corner % = share of cells in the (0, 0) triangle i + j < CORNER
    cornerPct = CORNER * (CORNER + 1) / 2 / COSTAS_ARRAY_SIZE ** 2 * 100
    source = f"sampled: NUM_ITERATIONS = {NUM_ITERATIONS}, PCT_RAND = {PCT_RAND}" if sampled else f"prev orders {NUM_PREV_ORDERS}"
    fig.suptitle(f"N = {COSTAS_ARRAY_SIZE}   |   corner break {'on' if CORNER_BREAK else 'off'} (i + j < {CORNER}, {cornerPct:.1f}% of cells)"
                 f"   |   diag break {'on' if DIAG_BREAK else 'off'}\n"
                 f"{source}   |   TRUE_WEIGHT = {TRUE_WEIGHT}, FALSE_WEIGHT = {FALSE_WEIGHT:.3g}")

    plt.tight_layout(rect=(0, 0, 1, 0.92))
    plt.show()

# just plot it for a given order m
# all the breaks on this order
def plotOrder(m):
    K = m * CORNER // COSTAS_ARRAY_SIZE
    P = symmetryBroken(loadOrder(m), K)

    grid = np.zeros((m, m))
    np.add.at(grid, (np.arange(m), P), 1)

    plt.figure(figsize=(7, 6))
    plt.imshow(grid, cmap="Greys", interpolation="nearest")
    plt.colorbar()
    plt.xticks(range(m))
    plt.yticks(range(m))
    plt.title(f"order {m}: {len(P)} arrays kept   |   corner break {'on' if CORNER_BREAK else 'off'} (i + j < {K})"
              f"   |   diag break {'on' if DIAG_BREAK else 'off'}")
    plt.tight_layout()
    plt.show()

def sampleScorecard():
    weights = returnWeightArray()
    baseClauses = encodeCostas(True).clauses
    constraintClauses = costasProperty(COSTAS_ARRAY_SIZE)

    for _ in range(NUM_ITERATIONS):
        solver = Minisat22()
        random.shuffle(baseClauses)
        solver.append_formula(baseClauses)

        # select random subset of constraint clauses
        sampledCostasClauses = random.sample(constraintClauses, int(len(constraintClauses) * PCT_RAND / 100))
        solver.append_formula(sampledCostasClauses)

        if solver.solve():
            model = solver.get_model()
            weights = updateArray(model, weights)

    return [val / NUM_ITERATIONS for val in weights]

def costasMain():
    # normal SAT
    satSolution = normal()
    groundTruth = [1 if xi > 0 else 0 for xi in satSolution[:COSTAS_ARRAY_SIZE ** 2]]

    # ALL SAT
    # groundTruth = findAllSolutions()

    weights = buildScorecard()
    plotAll(weights, groundTruth)

    # relaxed samples of order N instead of the data:
    # weights = sampleScorecard()
    # plotAll(weights, groundTruth, sampled=True)

plotOrder(16)
exit(0)

print(f"COSTAS_ARRAY_SIZE = {COSTAS_ARRAY_SIZE}, CORNER_BREAK = {CORNER_BREAK}, DIAG_BREAK = {DIAG_BREAK}, CORNER = {CORNER}, "
      f"NUM_PREV_ORDERS = {NUM_PREV_ORDERS}")

costasMain()
