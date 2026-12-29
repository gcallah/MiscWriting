# Economics Framing for CS Education: Explaining Greedy and Dynamic Algorithms Using "Opportunity Cost"

Gene Callahan (Tandon School of Engineering, New York University), Robert Murphy (Free Market Institute, Texas Tech University) and Anas Elghafari (Tandon School of Engineering, New York University)

## Abstract

Students of Computer Science often wonder when one can apply a greedy
algorithm to a problem, and when one must use the more complicated dynamic
programming. Here, we argue that the existing pedagogical literature does not
offer clear guidance on this issue and suggest improving computer science
pedagogy by borrowing a concept from economists: opportunity cost. Used in
economics to distinguish static from dynamic consumption problems, we argue it
can be used to distinguish between problems suitable for greedy algorithms
from those requiring dynamic programming.

## 1 Introduction

Greedy algorithms simply seize upon the "best" choice available at every step
in the algorithm. When applied to suitable problems, this sequence of locally
optimal choices will lead to the global optimum. Dynamic programming tracks the
impact of current choices on the chooser's ability to make other, future
choices, ones that might lead to a global optimum but would be blocked by
making the choice that "seems best" at any one moment. But when can one employ
a (simpler and faster) greedy algorithm, and when must one resort to (slower
and more complex) dynamic programming? The answer turns on the difference
between static and dynamic optimization problems. Specifically, in a static
optimization problem, the actor is confronted with "the same" problem
repeatedly, time and again. The choice in one period doesn't constrain the
options in future periods, and so the overall global optimum (for the entire
time horizon) coincides with the sequence of locally optimal decisions. In
contrast, in a truly dynamic optimization problem, the choice in one period may
significantly constrain the options available in future periods. Thus a
decision in the present period–even though it may appear optimal, given its
immediate consequences–may actually be a very poor decision, considered in the
long run. Economists use the concept of opportunity cost to capture the idea
that the true "downside" of a decision is the potential payoff that is now
rendered inaccessible because of the decision.

This paper aims to show that, while economics stresses the concept of
opportunity cost, and offers a clear distinction between static and dynamic
optimization problems, the distinction is not made as clearly in computer
science. And what's more, we suggest that the computer science literature,
especially the pedagogical literature, could benefit from incorporating this
distinction.

Here, for instance, is the way today's top algorithm textbook describes when a
greedy algorithm may be used:

> How can we tell whether a greedy algorithm will solve a particular
> optimization problem? No way works all the time, but the greedy-choice
> property and optimal substructure are the two key ingredients. If we can
> demonstrate that the problem has these properties, then we are well on our
> way to developing a greedy algorithm for it. (CLRS, p. 424)[3]

To reiterate, the economists' idea of the opportunity cost of a choice can help
clarify this situation. The opportunity cost of a choice is formally defined as
the value that the chooser places on the next-best alternative that was (or
will be) foregone in the making of the choice. (Gwartney et al. 2003, p.
10.)[5] For instance, we might be on the fence between going to Bangkok or to
Paris for our vacation. If, in the end, we choose Bangkok, then the opportunity
cost of the choice is the value we place on the vacation to Paris that we are
now unable to take.

There are choices for which the opportunity cost manifests itself immediately
at the moment of choice. For example, if we are choosing between blueberry and
apple pie, the cost we incur in choosing apple may be only the lack of pleasure
we could have received from eating the slice of blueberry pie instead; this
would be the case (perhaps) if we suppose the two choices require the same
amount of money, contain the same number of calories, have the same amount of
sugar, and so on.

On the other hand, if we are choosing between a slice of pie and a plate of
broccoli, we may want to consider future effects. We may enjoy the pie more at
the moment, but later regret its effect on our weight, or on our blood sugar
levels. The opportunity cost of choosing the pie now is not just forgoing the
immediate sensations associated with eating the broccoli, but also includes the
weight gain and blood sugar effects that will only occur in a future "period."

The first example is one in which a greedy algorithm can be used: We simply
choose the flavor of pie whose taste we prefer, since the future impact of
either choice is identical. There is no need to consider other periods. On the
other hand, when the choice has effects that spill over into future periods, as
in the pie versus broccoli example, we must resort to dynamic programming.

## 2 The Treatment of This Topic in the Computer Science Literature

The concept of opportunity cost is not unknown in the computer science
literature. For instance, Amir et al. [1] and Borgstrom (2000)[2] employ it to
analyze job scheduling problems in a metacomputer. Pillac et al. (2011) [7]
employ the concept in analyzing vehicle routing problems. Nevertheless, we have
not been able to find an instance in the computer science literature of
opportunity cost being used to guide the choice between a greedy approach and a
dynamic programming approach.

Lew comes close to stating the economist's distinction, but with less clarity:

> Informally, a "greedy" optimization algorithm solves a global minimization or
> maximization problem by making a sequence of locally optimal decisions. A
> decision is "local" or "myopic" if it is based on partial information that
> does not include global knowledge about future consequences of current
> decisions (Heyman and Sobel, 1984); thus, the current decision, once made,
> might turn out to be nonoptimal. (Lew 2006, p. 621)[6]

Lew later states:

> While we lack a general procedure to determine whether or not a canonical
> greedy algorithm is optimal, no general procedure exists for noncanonical
> greedy algorithms either.

## 3 The Treatment of This Topic in the Economic Literature

Ferguson and Lim [4] capture this idea in their distinction between static and
dynamic consumption problems:

> In a static consumption problem the opportunity cost of spending an amount of
> money to buy a unit of one commodity (and deriving the marginal utility
> associated with consuming one more unit of that commodity) is the largest
> extra utility that would have been derived from spending money some other on
> some other commodity. In a dynamic problem the opportunity cost of spending
> today is the largest extra lifetime utility we could have derived from saving
> the money and spending it at some point in the future.

In their terms, when we have a static consumption problem (i.e., the
opportunity cost is confined to the current period), we can use a greedy
algorithm. When the opportunity cost must be considered over future periods, we
must resort to a more complicated technique, such as dynamic programming.

We can illustrate this distinction with two simple examples, which are both
typical optimization problems of the kind students might encounter in an
economics graduate program. First, suppose a manager must decide how many
units of output $Y_t$ to produce each period $t$, from $t = 1$ to $N$, given
the market price $P_t$ of the output at time $t$, and where the total cost in
period $t$ is a function of the level of output and is given by
$C_t(Y_t) = 1000 + Y_t^2$.

In an economics problem of this sort, the only "global check" that we would
have to perform, is to make sure that the manager wants to keep the plant in
operation at all (and keep suffering the fixed cost of 1000 each period). But,
assuming that the plant stays in operation, then solving the "myopic" or
"greedy" optimization period by period, will also yield the long-run or global
optimum.

In contrast, consider a different type of problem–which is, again, typical in
a graduate economics program. Suppose a household has a stock of capital goods
each period, $K_t$, that it uses in a production function $f$ to produce
output according to $Y_t = f(K_t)$. Now each period the household must decide
how much of the new output to consume as $C_t$, and how much to devote to gross
investment and augment the capital stock to be carried forward to next period.
However, there is also physical depreciation by a factor of $0 < \delta < 1$,
meaning the proportion of the capital stock that is used up each period during
production. When the household consumes, it receives an immediate burst of
utility according to the function $u(C_t)$. However, from the perspective of
period $t$, a burst of utility accruing next period will be discounted and only
register as $\beta u(C_{t+1})$, where $0 < \beta < 1$.

Given this setup, the household wants to optimize its lifetime flow of utility
by choosing the optimal path of consumption in each discrete time period. In
principle this is a difficult problem, but standard techniques on recursive
problems (see e.g. Stokey and Lucas 1989 [8]) show how to set up a "Bellman
equation" using a value function:

$$V(K_t) = \max\{u(C_t) + \beta V(K_{t+1})\}$$

such that:

$$K_{t+1} = f(K_t) - C_t + (1 - \delta) K_t$$[^1]

The intuition behind the Bellman equation is that the value in period $t$ of
holding $K_t$ of capital, is the present discounted flow of future bursts of
utility, assuming that the household chooses optimally this period and in all
future periods. But by definition, $V(K_{t+1})$ is the value next period for
the household at that point, given that it has inherited $K_{t+1}$ capital
stock from period $t$. Thus, the term inside the $max$ operator captures the
opportunity cost involved: increasing $C_t$ this period boosts immediate
gratification in terms of the utility function, but because of the constraint
it reduces the amount of capital passed on to the next period.

In this type of problem, it would be obviously foolish to maximize utility in
the present period, disregarding the future. Therefore, it is the epitome of a
problem conducive to dynamic programming methods for the solution.

## 4 Application to Choosing between Greedy and Dynamic Algorithms

To show the explanatory power of the concept of opportunity cost, contrast two
graph problems: finding the longest (or maximum-benefit) path between two
nodes, versus finding the maximum spanning tree. We know that a greedy approach
is not guaranteed to find the maximum-benefit path but is guaranteed to find
the maximum spanning tree. So, can we motivate this distinction using the
notion of opportunity cost?

<figure class="illustration center diagram" style="--fig-width: 60%">
<img src="graphics/example-graph.jpg" alt="A directed graph with eight nodes. From a, edges go to b (weight 2), c (weight 3) and d (weight 5). Then b to f (2) and f to h (4); c to e (8) and e to h (2); d to g (2) and g to h (1)." width="361" height="209">
<figcaption>

Fig. 1. Example Graph

</figcaption>
</figure>

### 4.1 Dynamic Programming case: Finding Maximum-Benefit Path

Without loss of generality, we will use Figure 1 for illustration. We will
define the opportunity cost of choosing an edge $x-y$ to be the utility of the
best forgone path. So, in this particular example where 3 distinct paths exist
from $a$ to $h$, choosing edge $a-d$ means forgoing two paths: $a-b-f-h$ and
$a-c-e-h$. So, the opportunity cost of this choice is the maximum utility of
these 2 paths

$$OPPCOST(a-d) = MAX\{u(a-b-f-h), u(a-c-e-h)\}$$

Given the task of finding the maximum utility path from a to h, the 3 initial
choices are: $a-b$, $a-c$, $a-d$, at utilities 2, 3, and 5, respectively. A
greedy approach for this task would choose $a-d$ since it is the edge with the
maximum utility, and a student who is new to this topic will not immediately
see why this is not an optimal choice. However, the sub-optimality of this
choice can be illustrated by prompting the student to consider not only the
utility of each edge, but the opportunity cost as well.

$$OPPCOST(a-b) = MAX\{u(a-c-e-h), u(a-d-g-h)\} = u(a-c-e-h) = 13$$

$$OPPCOST(a-c) = MAX\{u(a-b-f-h), u(a-d-g-h)\} = u(a-b-f-h) = 8$$

$$OPPCOST(a-d) = MAX\{u(a-b-f-h), u(a-c-e-h)\} = u(a-c-e-h) = 13$$

In this case, edge $a-d$ has the opportunity cost of the utility of the better
of the two forgone paths: $a-b-f-h$ and $a-c-e-h$, which is 13. Similarly, the
opportunity cost of choosing $a-b$ is also 13. However, considering the
opportunity cost of $a-c$ reveals something interesting: the utility of the
best forgone path is 8. This is 5 units lower than $OPPCOST(a-d)$, the greedy
choice. This demonstrates that taking the greedy option, while it yields 2
units higher in immediate utility, will cause us to miss out on 5 units of
utility. As such, the greedy local choice is a worse choice overall.

### 4.2 Greedy case: Finding the Maximum-Spanning Tree

Let us now consider a task where a greedy approach yields the optimal solution
and see how the suitability of the greedy approach can be grounded in the
language of opportunity cost.

Recall that a spanning tree of a graph G is a tree that includes all vertices
of G, and that a spanning tree is said to be "maximum" if no other spanning
tree has a higher sum for the weights of its edges. A maximum spanning tree for
a graph can be found using Kruskal's algorithm: given a graph G, we order the
set of edges by descending weight and continually add the highest-weighted edge
connecting two vertices that are not yet connected in our tree. We stop when a
spanning tree is obtained. In this greedy algorithm it is guaranteed that the
resulting spanning tree will be maximum. We will show how the concept
introduced above can be used to illustrate this case, where the greedy choice
coincides with the optimal one.

In applying Kruskal to the example graph above, the ordering of the edges we
obtain is
$[c-e: 8, a-d: 5, f-h: 4, a-c: 3, a-b: 2, b-f: 2, d-g: 2, e-h: 2, g-h: 1]$.
Applying the same definition for opportunity cost as above (max utility of
forgone path) we get that $OPPCOST(c-e) = 5$, while $OPPCOST(a-d) = 8$,
$OPPCOST(f-h) = 8$, and so on. Since the choice of an edge does not restrict
future choices, the greedy choice will not have a higher opportunity cost than
any non-greedy choice. We can see that the greedy choice always has the lowest
opportunity cost, demonstrating that a greedy algorithm applied to this task
will yield the optimal solution.

## 5 Conclusion

The practice of dynamic programming arose in the context of operational
planning, where the idea of opportunity costs was generally understood. But as
computer scientists began to treat the topic in algorithms textbooks and
elsewhere, the economic context of these sorts of problems receded into the
background, while pure algorithmic analysis came to the fore. Unfortunately, in
the process, an important concept–that of opportunity cost–was lost, even
though it is of great help in distinguishing cases where dynamic programming
must be employed versus ones in which a greedy algorithm is sufficient. We
recommend re-introducing the concept of opportunity cost into the computer
science literature, as we believe it has great pedagogical value.

## References

[1] Yair Amir, Baruch Awerbuch, Amnon Barak, R Sean Borgstrom, and Arie Keren.
2000. An opportunity cost approach for job assignment in a scalable computing
cluster. *IEEE Transactions on parallel and distributed Systems* 11, 7 (2000),
760–768.

[2] R Sean Borgstrom, Baruch Awerbuch, and Yair Amir. 2001. A cost-benefit
approach to resource allocation in scalable metacomputers. Technical Report.
JOHNS HOPKINS UNIV BALTIMORE MD.

[3] Thomas H Cormen, Charles E Leiserson, Ronald L Rivest, and Clifford Stein.
2009. *Introduction to algorithms*. MIT press.

[4] Brian Ferguson and Guay Lim. 2005. *Discrete time dynamic economic models:
Theory and empirical applications*. Routledge.

[5] James D Gwartney, Richard L Stroup, S Russell Sobel, and David A
Macpherson. 2003. *Economics: private and public choice*. 10 Th. Editions.
Thomson, South Western (2003).

[6] Art Lew. 2006. Canonical greedy algorithms and dynamic programming.
*Control and Cybernetics* 35, 3 (2006), 621–643.

[7] Victor Pillac, Christelle Guéret, and Andrés Medaglia. 2011. Dynamic
vehicle routing problems: State of the art and prospects. (2011).

[8] Nancy L Stokey. 1989. *Recursive methods in economic dynamics*. Harvard
University Press.

© 2020 Copyright held by the authors.

[^1]: Both to ensure a well-defined problem and to match the math with the
    economic intuition, such problems would carry further assumptions on the
    functional forms, for example insisting that the first derivatives of
    $f()$ and $u()$ were positive while the second derivatives were negative,
    and that the limit of the first derivative of $u(x)$ as $x \to 0$ is
    infinity. We are neglecting an exhaustive treatment of these subtleties for
    the present discussion, because the important thing is to show how the
    economics literature determines when to formally use dynamic programming.
