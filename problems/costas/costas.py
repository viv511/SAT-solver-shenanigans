from pysat.formula import CNF
from pysat.card import CardEnc, EncType

'''
Use the difference triangle construction:
If it has distinct non zero entries in each row, for each row, then the Costas array is valid

A sample 5x5 Costas Array (CA) would be like [5, 2, 4, 3, 1]

Let an arbitrary CA be [x1, x2, ... x{n-1}, xn]

We have to use a one-hot encoding for each of these xi's to pick the height
- so we'll need n^2 literals to represent the potential CA
- and then apply constraints
'''

'''
Constraints:
- Each column has one height
- Each height is used once
- Costas Property through diff triangle
'''

def x(i, j, N):
    return i * N + j + 1

def exactlyOneHeightPerColumn(i, N):
    L = []
    for j in range(N):
        L.append(x(i, j, N))

    cardConstraint = CardEnc.equals(L, bound=1, encoding=EncType.pairwise)
    return cardConstraint.clauses

def eachHeightUsedOnce(i, N):
    L = []
    for j in range(N):
        L.append(x(j, i, N))

    cardConstraint = CardEnc.equals(L, bound=1, encoding=EncType.pairwise)
    return cardConstraint.clauses

# normal parallelogram version
def costasProperty(N):
    clauses = []

    # for each fixed row k, forall (u, v) in row k, d(u, k) != d(v, k)
    # expand each out, set conjunction via assump, demorgans to get clause
    for k in range(1, N):
        for u in range(N - k):
            for v in range(u + 1, N - k):
                for z in range(-(N - 1), N):
                    if z == 0:
                        continue
                    for a in range(N):
                        if a + z < 0 or a + z >= N:
                            continue
                        for b in range(N):
                            if a == b: continue    # maybe delete
                            if b + z < 0 or b + z >= N:
                                continue

                            clauses.append([
                                -x(u, a, N),
                                -x(u + k, a + z, N),
                                -x(v, b, N),
                                -x(v + k, b + z, N)
                            ])
    return clauses

# difference construction version
def costasPropertyDiff(N, topId):
    clauses = []
    for k in range(1, (N - 1) // 2 + 1):
        for z in range(-(N - 1), N):
            if z == 0:
                continue
            D = []
            for i in range(N - k):
                topId += 1
                D.append(topId)
                for a in range(N):
                    if 0 <= a + z < N:
                        clauses.append([-x(i, a, N), -x(i + k, a + z, N), topId])
            cardConstraint = CardEnc.atmost(D, bound=1, top_id=topId, encoding=EncType.seqcounter)
            clauses.extend(cardConstraint.clauses)
            topId = max(topId, cardConstraint.nv)
    return clauses, topId

def corner(N, K, flipI, flipJ):
    cells = []
    for i in range(N):
        for j in range(N):
            a = N - 1 - i if flipI else i
            b = N - 1 - j if flipJ else j
            if a + b < K:
                cells.append(x(i, j, N))
    return cells

def cornerBreak(N, K, topId):
    clauses = []

    first = set(corner(N, K, False, False))
    for flipI, flipJ in [(True, False), (False, True), (True, True)]:
        other = set(corner(N, K, flipI, flipJ))
        lits = sorted(first - other) + [-v for v in sorted(other - first)]
        if lits == []:
            continue

        cardConstraint = CardEnc.atmost(lits=lits, bound=len(other - first), top_id=topId, encoding=EncType.totalizer)
        clauses.extend(cardConstraint.clauses)
        topId = max(topId, cardConstraint.nv)

    return clauses

def diagBreak(N, topId):
    clauses = []

    t = topId + 1
    for a in range(N):
        for b in range(a):
            clauses.append([-x(0, a, N), -x(b, 0, N), t])

    below = [x(i, j, N) for i in range(N) for j in range(i)]
    above = [x(i, j, N) for i in range(N) for j in range(i + 1, N)]
    cardConstraint = CardEnc.atmost(lits=below + [-v for v in above] + [t], bound=len(above), top_id=t, encoding=EncType.totalizer)
    clauses.extend(cardConstraint.clauses)

    return clauses

def generateCostasCNF(N, K, addDiagBreak, baseOnly):
    cnf = CNF()

    # Column + Height constraints, respectively:
    for i in range(N):
        cnf.extend(exactlyOneHeightPerColumn(i, N))
        cnf.extend(eachHeightUsedOnce(i, N))

    if K > 0:
        cnf.extend(cornerBreak(N, K, cnf.nv))
    if addDiagBreak:
        cnf.extend(diagBreak(N, cnf.nv))

    rowColClauseCount = len(cnf.clauses)

    if baseOnly:
        return cnf

    # Costas property clauses:
    cnf.extend(costasProperty(N))
    # cnf.extend(costasPropertyDiff(N, cnf.nv)[0])

    costasClauseCount = len(cnf.clauses) - rowColClauseCount

    print(f"Pct of row/col clauses to costas clauses: {rowColClauseCount / costasClauseCount * 100:.2f}%")

    return cnf
