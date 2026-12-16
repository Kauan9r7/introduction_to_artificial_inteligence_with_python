import sys

from crossword import *


class CrosswordCreator():

    def __init__(self, crossword):
        """
        Create new CSP crossword generate.
        """
        self.crossword = crossword
        self.domains = {
            var: self.crossword.words.copy()
            for var in self.crossword.variables
        }

    def letter_grid(self, assignment):
        """
        Return 2D array representing a given assignment.
        """
        letters = [
            [None for _ in range(self.crossword.width)]
            for _ in range(self.crossword.height)
        ]
        for variable, word in assignment.items():
            direction = variable.direction
            for k in range(len(word)):
                i = variable.i + (k if direction == Variable.DOWN else 0)
                j = variable.j + (k if direction == Variable.ACROSS else 0)
                letters[i][j] = word[k]
        return letters

    def print(self, assignment):
        """
        Print crossword assignment to the terminal.
        """
        letters = self.letter_grid(assignment)
        for i in range(self.crossword.height):
            for j in range(self.crossword.width):
                if self.crossword.structure[i][j]:
                    print(letters[i][j] or " ", end="")
                else:
                    print("█", end="")
            print()

    def save(self, assignment, filename):
        """
        Save crossword assignment to an image file.
        """
        from PIL import Image, ImageDraw, ImageFont
        cell_size = 100
        cell_border = 2
        interior_size = cell_size - 2 * cell_border
        letters = self.letter_grid(assignment)

        # Create a blank canvas
        img = Image.new(
            "RGBA",
            (self.crossword.width * cell_size,
             self.crossword.height * cell_size),
            "black"
        )
        font = ImageFont.truetype("assets/fonts/OpenSans-Regular.ttf", 80)
        draw = ImageDraw.Draw(img)

        for i in range(self.crossword.height):
            for j in range(self.crossword.width):

                rect = [
                    (j * cell_size + cell_border,
                     i * cell_size + cell_border),
                    ((j + 1) * cell_size - cell_border,
                     (i + 1) * cell_size - cell_border)
                ]
                if self.crossword.structure[i][j]:
                    draw.rectangle(rect, fill="white")
                    if letters[i][j]:
                        _, _, w, h = draw.textbbox((0, 0), letters[i][j], font=font)
                        draw.text(
                            (rect[0][0] + ((interior_size - w) / 2),
                             rect[0][1] + ((interior_size - h) / 2) - 10),
                            letters[i][j], fill="black", font=font
                        )

        img.save(filename)

    def solve(self):
        """
        Enforce node and arc consistency, and then solve the CSP.
        """
        self.enforce_node_consistency()
        self.ac3()
        return self.backtrack(dict())

    def enforce_node_consistency(self):
        """
        Update `self.domains` such that each variable is node-consistent.
        (Remove any values that are inconsistent with a variable's unary
         constraints; in this case, the length of the word.)
        """  
        for var in self.domains:
            self.domains[var] = {
                word for word in self.domains[var]
                if len(word) == var.length
            }

    def revise(self, x, y):
        """
        Make variable `x` arc consistent with variable `y`.
        To do so, remove values from `self.domains[x]` for which there is no
        possible corresponding value for `y` in `self.domains[y]`.

        Return True if a revision was made to the domain of `x`; return
        False if no revision was made.
        """
        revised = False
        overlap = self.crossword.overlaps[x, y]
        if overlap is None:
            return False

        i, j = overlap
        to_remove = set()
        for word_x in self.domains[x]:
            if not any(word_x[i] == word_y[j] and word_x != word_y for word_y in self.domains[y]):
                to_remove.add(word_x)
                revised = True

        self.domains[x] -= to_remove
        return revised

    def ac3(self, arcs=None):
        """
        Update `self.domains` such that each variable is arc consistent.
        If `arcs` is None, begin with initial list of all arcs in the problem.
        Otherwise, use `arcs` as the initial list of arcs to make consistent.

        Return True if arc consistency is enforced and no domains are empty;
        return False if one or more domains end up empty.
        """
        if arcs is None:
            queue = [
                (x, y) for (x, y), overlap in self.crossword.overlaps.items()
                if overlap is not None
            ]
        else:
            queue = list(arcs)

        while queue:
            v1, v2 = queue.pop(0)
            if self.revise(v1, v2):
                if len(self.domains[v1]) == 0:
                    return False
                for neighbor in self.crossword.neighbors(v1):
                    if neighbor != v2:
                        queue.append((neighbor, v1))
        return True

    def assignment_complete(self, assignment):
        """
        Return True if `assignment` is complete (i.e., assigns a value to each
        crossword variable); return False otherwise.
        """
        return len(assignment) == len(self.crossword.variables)

    def consistent(self, assignment):
        """
        Return True if `assignment` is consistent (i.e., words fit in crossword
        puzzle without conflicting characters); return False otherwise.
        """
        if len(set(assignment.values())) != len(assignment):
            return False

        for var, word in assignment.items():
            if var.length != len(word):
                return False

        for (v1, v2), overlap in self.crossword.overlaps.items():
            if overlap is None:
                continue
            if v1 in assignment and v2 in assignment:
                i, j = overlap
                if assignment[v1][i] != assignment[v2][j]:
                    return False
        return True

    def order_domain_values(self, var, assignment):
        """
        Return a list of values in the domain of `var`, in order by
        the number of values they rule out for neighboring variables.
        The first value in the list, for example, should be the one
        that rules out the fewest values among the neighbors of `var`.
        """
        rank = {word: 0 for word in self.domains[var]}

        for neighbor in self.crossword.neighbors(var):
            if neighbor in assignment:
                continue
            i, j = self.crossword.overlaps[var, neighbor]
            for w1 in self.domains[var]:
                for w2 in self.domains[neighbor]:
                    if w1[i] != w2[j] or w1 == w2:
                        rank[w1] += 1

        return sorted(rank, key=rank.get)

    def select_unassigned_variable(self, assignment):
        """
        Return an unassigned variable not already part of `assignment`.
        Choose the variable with the minimum number of remaining values
        in its domain. If there is a tie, choose the variable with the highest
        degree. If there is a tie, any of the tied variables are acceptable
        return values.
        """

        chosen = None
        min_w, max_n = float("inf"), float("-inf")
        for var in self.crossword.variables:
            if var not in assignment:
                nmr_w = len(self.domains[var])
                nmr_n = len(self.crossword.neighbors(var))
                if nmr_w < min_w or (nmr_w == min_w and nmr_n > max_n):
                    min_w = nmr_w
                    max_n = nmr_n
                    chosen = var
        return chosen
                        
    def backtrack(self, assignment, depth=0):
        """
        Using Backtracking Search, take as input a partial assignment for the
        crossword and return a complete assignment if possible to do so.

        `assignment` is a mapping from variables (keys) to words (values).

        If no assignment is possible, return None.
        """

        indent = "  " * depth

        # 1. Caso base
        if self.assignment_complete(assignment):
            print(f"{indent}✅ Solução completa encontrada!")
            return assignment

        # 2. Escolhe próxima variável (MRV + Degree)
        var = self.select_unassigned_variable(assignment)
        print(f"{indent}🔎 Variável escolhida: {var} (domínio: {len(self.domains[var])} palavras)")

        # 3. Testa cada palavra ordenada pelo LCV
        for word in self.order_domain_values(var, assignment):
            print(f"{indent}➡️ Tentando {var} = '{word}'")
            assignment[var] = word

            if self.consistent(assignment):
                saved_domains = {v: d.copy() for v, d in self.domains.items()}
                self.domains[var] = {word}

                arcs = [
                    (neighbor, var)
                    for neighbor in self.crossword.neighbors(var)
                    if neighbor not in assignment
                ]

                antes = sum(len(d) for d in self.domains.values())
                ac3_ok = self.ac3(arcs)
                depois = sum(len(d) for d in self.domains.values())

                if ac3_ok:
                    print(f"{indent}   ⚡ AC-3 OK | Opções totais nos domínios: {antes} -> {depois}")
                    result = self.backtrack(assignment, depth + 1)
                    if result is not None:
                        return result
                else:
                    print(f"{indent}   ❌ AC-3 detectou domínio vazio! Podando ramo cedo.")

                self.domains = saved_domains

            print(f"{indent}↩️ Backtrack: desfazendo {var} = '{word}'")
            del assignment[var]

        return None

def main():

    # Check usage
    if len(sys.argv) not in [3, 4]:
        sys.exit("Usage: python generate.py structure words [output]")

    # Parse command-line arguments
    structure = sys.argv[1]
    words = sys.argv[2]
    output = sys.argv[3] if len(sys.argv) == 4 else None

    # Generate crossword
    crossword = Crossword(structure, words)
    creator = CrosswordCreator(crossword)
    assignment = creator.solve()

    # Print result
    if assignment is None:
        print("No solution.")
    else:
        creator.print(assignment)
        if output:
            creator.save(assignment, output)


if __name__ == "__main__":
    main()
