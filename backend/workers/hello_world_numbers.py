"""
Calculate "hello world" in numbers using different methods.
"""

def hello_world_ascii():
    """
    Convert 'hello world' to ASCII values.
    Returns a list of ASCII codes for each character.
    """
    text = "hello world"
    return [ord(char) for char in text]


def hello_world_alphabet():
    """
    Convert 'hello world' to alphabet positions (a=1, b=2, etc.).
    Non-letters are represented as 0.
    Returns a list of positions for each character.
    """
    text = "hello world".lower()
    positions = []
    for char in text:
        if char.isalpha():
            positions.append(ord(char) - ord('a') + 1)
        else:
            positions.append(0)  # Space or non-letter
    return positions


def hello_world_sum():
    """
    Calculate the sum of ASCII values for 'hello world'.
    Returns the total sum.
    """
    return sum(ord(char) for char in "hello world")


# Example usage
if __name__ == "__main__":
    print("=== Hello World in Numbers ===\n")
    
    print("ASCII Values:")
    ascii_vals = hello_world_ascii()
    print(f"  Letters:    {'  '.join('hello world')}")
    print(f"  ASCII:      {ascii_vals}")
    
    print("\nAlphabet Positions:")
    alpha_vals = hello_world_alphabet()
    print(f"  Letters:    {'  '.join('hello world')}")
    print(f"  Positions:  {alpha_vals}")
    
    print("\nASCII Sum:")
    total = hello_world_sum()
    print(f"  Sum of all ASCII values: {total}")
