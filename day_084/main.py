matrix=[[None for _ in range(9)] for _ in range(9)]
def place_answer(row, col, symbol):
    """
    This function takes an answer as input and places it in the appropriate location.
    
    Parameters:
    answer (str): the letters A, B, C, D, E, F, G, H, I
    
    Returns:
    None
    """
    matrix[row][col] = symbol
    print("\n")
    for r in range(3):
        for c in range(3):
            if matrix[r][c] is not None:
                print(matrix[r][c], end=" ")
            else:
                print(" ", end=" ")
            if c < 2:
                print("|", end=" ")
        print()
        if r < 2:
            print("--+--+--")

    print("\n")
    print(f"Placing the answer at row {row}, column {col}")
    return matrix

def winner_check(arr):
    """
    This function checks if a player has won the game.
    
    Parameters:
    arr (list): a list of tuples representing the player's moves
    
    Returns:
    bool: True if the player has won, False otherwise
    """
    # Check rows
    for r in range(3):
        if all((r, c) in arr for c in range(3)):
            return True
    # Check columns
    for c in range(3):
        if all((r, c) in arr for r in range(3)):
            return True
    # Check diagonals
    if all((i, i) in arr for i in range(3)) or all((i, 2 - i) in arr for i in range(3)):
        return True
    return False

symbol1 = input("Enter the symbol you want to use: ").capitalize()

if symbol1 == "X":
    symbol2 = "O"
elif symbol1 == "O":
    symbol2 = "X"

arr1 = []
arr2 = []

turn = 0
play = True
while play == True:
        
    while turn < 9:
        if turn%2 == 0:    
            symbol = symbol1
            print(f"\nPlayer 1's turn ({symbol})")
            row = int(input("Enter the row (0-8): "))
            col = int(input("Enter the column (0-8): "))
            if 0 <= row < 9 and 0 <= col < 9:
                place_answer(row, col, symbol)
                turn += 1
                arr1.append((row, col))
                print(f"Player 1 array {arr1}")
                print("____________________________________________________________")
                if winner_check(arr1):
                    print("Player 1 wins!")
                    break
        else: 
            symbol = symbol2
            print(f"\nPlayer 2's turn ({symbol}):")
            row = int(input("Enter the row (0-8): "))
            col = int(input("Enter the column (0-8): "))
            if 0 <= row < 9 and 0 <= col < 9:
                place_answer(row, col, symbol) 
                turn += 1
                arr2.append((row, col))
                print(f"Player 2 array {arr2}")
                print("____________________________________________________________")
                if winner_check(arr2):
                    print("Player 2 wins!")
                    break
    replay = input("\n\nDo you want to play again? (Y/N): ").upper()
    if replay == "Y":
        matrix=[[None for _ in range(9)] for _ in range(9)]
        arr1 = []
        arr2 = []
        turn = 0
        play = True
    else:
        print("\nThanks for playing!")
        play = False
        break