/** Cases d'un alignement de 4 (ou plus) présent sur le plateau, ou liste vide. */
export function findWinningCells(board: number[][]): { row: number; col: number }[] {
  const rows = board.length;
  const cols = board[0]?.length ?? 0;
  const dirs = [
    [0, 1],
    [1, 0],
    [1, 1],
    [1, -1],
  ];
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const p = board[r][c];
      if (!p) continue;
      for (const [dr, dc] of dirs) {
        const pr = r - dr;
        const pc = c - dc;
        if (pr >= 0 && pr < rows && pc >= 0 && pc < cols && board[pr][pc] === p) continue;
        const cells = [{ row: r, col: c }];
        let rr = r + dr;
        let cc = c + dc;
        while (rr >= 0 && rr < rows && cc >= 0 && cc < cols && board[rr][cc] === p) {
          cells.push({ row: rr, col: cc });
          rr += dr;
          cc += dc;
        }
        if (cells.length >= 4) return cells;
      }
    }
  }
  return [];
}

/** Mots du jeu : le serveur dit encore « pion », l'interface dit « cube ». */
export function gameWords(text: string): string {
  return text.replace(/\bpion(s?)\b/g, "cube$1").replace(/\bPion(s?)\b/g, "Cube$1");
}
