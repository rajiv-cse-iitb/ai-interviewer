"""LeetCode-style coding problem bank.

Each problem mirrors the LeetCode structure: title, difficulty, tags, a
description with worked examples and constraints, a starter-code stub in
LeetCode style (``class Solution``), a reference solution with approach and
complexity, and test cases. The first ``visible_tests`` cases are shown to
the candidate before running; the rest are hidden until submit.

Problem statements are written in this project's own words. Additional
problems can be indexed from a JSON file (see ``PROBLEMS_JSON_PATH``,
default ``data/problems.json``): a list of objects with the same fields.
External entries override built-in entries with the same slug.
"""

import json

from .config import ROOT, settings

DIFFICULTIES = ("Easy", "Medium", "Hard")

BUILTIN_PROBLEMS: list[dict] = [
    {
        "slug": "two-sum",
        "title": "Two Sum",
        "difficulty": "Easy",
        "tags": ["Array", "Hash Table"],
        "func_name": "twoSum",
        "description": "Given an array of integers nums and an integer target, return the indices of the two numbers that add up to target. Each input has exactly one solution, and the same element cannot be used twice. You may return the answer in any order.",
        "examples": [
            {"input": "nums = [2,7,11,15], target = 9", "output": "[0,1]", "explanation": "nums[0] + nums[1] == 9"},
            {"input": "nums = [3,2,4], target = 6", "output": "[1,2]"},
        ],
        "constraints": ["2 <= nums.length <= 10^4", "-10^9 <= nums[i] <= 10^9", "-10^9 <= target <= 10^9", "Exactly one valid answer exists"],
        "hints": ["A hash map from value to index lets you look up the complement in one step.", "Check the complement before inserting the current value so an element is not reused."],
        "starter_code": "from typing import List\n\n\nclass Solution:\n    def twoSum(self, nums: List[int], target: int) -> List[int]:\n        # TODO: return the indices of the two numbers that add up to target.\n        return []\n",
        "solution": {
            "approach": ["Scan once, keeping a map from each seen value to its index.", "For each value x, the needed complement is target - x.", "If the complement is already in the map, return both indices.", "Otherwise store x and continue."],
            "complexity": "Time O(n), space O(n)",
            "code": "from typing import List\n\n\nclass Solution:\n    def twoSum(self, nums: List[int], target: int) -> List[int]:\n        seen = {}\n        for i, x in enumerate(nums):\n            j = seen.get(target - x)\n            if j is not None:\n                return [j, i]\n            seen[x] = i\n        return []\n",
        },
        "visible_tests": 2,
        "tests": [
            {"args": [[2, 7, 11, 15], 9], "expected": [0, 1]},
            {"args": [[3, 2, 4], 6], "expected": [1, 2]},
            {"args": [[3, 3], 6], "expected": [0, 1]},
            {"args": [[1, 5, 2, 8], 10], "expected": [2, 3]},
            {"args": [[-1, 2, 0, 5], 1], "expected": [0, 1]},
        ],
    },
    {
        "slug": "valid-parentheses",
        "title": "Valid Parentheses",
        "difficulty": "Easy",
        "tags": ["String", "Stack"],
        "func_name": "isValid",
        "description": "Given a string s consisting of brackets ()[]{} , decide whether it is valid. A string is valid when every opening bracket is closed by the same type of bracket and the pairs close in the correct order.",
        "examples": [
            {"input": "s = \"()\"", "output": "true"},
            {"input": "s = \"()[]{}\"", "output": "true"},
            {"input": "s = \"(]\"", "output": "false"},
            {"input": "s = \"([)]\"", "output": "false", "explanation": "The brackets close in the wrong order."},
        ],
        "constraints": ["1 <= s.length <= 10^4", "s consists of parentheses only: ()[]{}"],
        "hints": ["Use a stack: push each opening bracket and match it when its closing bracket appears.", "A closing bracket with an empty stack, or a mismatch with the top, means invalid."],
        "starter_code": "class Solution:\n    def isValid(self, s: str) -> bool:\n        # TODO: decide whether the bracket string is valid.\n        return False\n",
        "solution": {
            "approach": ["Map each closing bracket to its opening partner.", "Push opening brackets on a stack.", "On a closing bracket, the stack top must be its partner, otherwise the string is invalid.", "The string is valid exactly when the stack ends empty."],
            "complexity": "Time O(n), space O(n)",
            "code": "class Solution:\n    def isValid(self, s: str) -> bool:\n        pairs = {')': '(', ']': '[', '}': '{'}\n        stack = []\n        for ch in s:\n            if ch in pairs:\n                if not stack or stack.pop() != pairs[ch]:\n                    return False\n            else:\n                stack.append(ch)\n        return not stack\n",
        },
        "visible_tests": 2,
        "tests": [
            {"args": ["()"], "expected": True},
            {"args": ["()[]{}"], "expected": True},
            {"args": ["(]"], "expected": False},
            {"args": ["([)]"], "expected": False},
            {"args": [""], "expected": True},
            {"args": ["{[]}"], "expected": True},
            {"args": ["((("], "expected": False},
        ],
    },
    {
        "slug": "best-time-to-buy-and-sell-stock",
        "title": "Best Time to Buy and Sell Stock",
        "difficulty": "Easy",
        "tags": ["Array", "Dynamic Programming", "Greedy"],
        "func_name": "maxProfit",
        "description": "You are given an array prices where prices[i] is the price of a stock on day i. Choose one day to buy and a later day to sell to maximize profit. Return the maximum profit, or 0 if no profitable transaction exists. You may complete at most one transaction.",
        "examples": [
            {"input": "prices = [7,1,5,3,6,4]", "output": "5", "explanation": "Buy on day 2 at price 1 and sell on day 5 at price 6."},
            {"input": "prices = [7,6,4,3,1]", "output": "0", "explanation": "No transaction makes a profit."},
        ],
        "constraints": ["1 <= prices.length <= 10^5", "0 <= prices[i] <= 10^4"],
        "hints": ["Track the cheapest price seen so far while scanning once.", "The best sale uses the current price minus that minimum."],
        "starter_code": "from typing import List\n\n\nclass Solution:\n    def maxProfit(self, prices: List[int]) -> int:\n        # TODO: return the maximum profit from one buy and one later sell.\n        return 0\n",
        "solution": {
            "approach": ["Track the minimum price seen so far.", "For each price, candidate profit is the price minus that minimum.", "Keep the best candidate and update the minimum as you scan.", "Return the best profit, never below zero."],
            "complexity": "Time O(n), space O(1)",
            "code": "from typing import List\n\n\nclass Solution:\n    def maxProfit(self, prices: List[int]) -> int:\n        lowest = None\n        best = 0\n        for price in prices:\n            if lowest is None or price < lowest:\n                lowest = price\n            best = max(best, price - lowest)\n        return best\n",
        },
        "visible_tests": 2,
        "tests": [
            {"args": [[7, 1, 5, 3, 6, 4]], "expected": 5},
            {"args": [[7, 6, 4, 3, 1]], "expected": 0},
            {"args": [[1, 2, 3, 4, 5]], "expected": 4},
            {"args": [[2, 4, 1]], "expected": 2},
            {"args": [[5]], "expected": 0},
        ],
    },
    {
        "slug": "contains-duplicate",
        "title": "Contains Duplicate",
        "difficulty": "Easy",
        "tags": ["Array", "Hash Table", "Sorting"],
        "func_name": "containsDuplicate",
        "description": "Given an integer array nums, return true if any value appears at least twice, and false if every element is distinct.",
        "examples": [
            {"input": "nums = [1,2,3,1]", "output": "true"},
            {"input": "nums = [1,2,3,4]", "output": "false"},
        ],
        "constraints": ["1 <= nums.length <= 10^5", "-10^9 <= nums[i] <= 10^9"],
        "hints": ["Insert values into a set one by one.", "If a value is already present when you insert it, a duplicate exists."],
        "starter_code": "from typing import List\n\n\nclass Solution:\n    def containsDuplicate(self, nums: List[int]) -> bool:\n        # TODO: return True if any value repeats.\n        return False\n",
        "solution": {
            "approach": ["Keep a set of values seen so far.", "If the current value is in the set, return True.", "Otherwise add it and continue."],
            "complexity": "Time O(n), space O(n)",
            "code": "from typing import List\n\n\nclass Solution:\n    def containsDuplicate(self, nums: List[int]) -> bool:\n        seen = set()\n        for x in nums:\n            if x in seen:\n                return True\n            seen.add(x)\n        return False\n",
        },
        "visible_tests": 2,
        "tests": [
            {"args": [[1, 2, 3, 1]], "expected": True},
            {"args": [[1, 2, 3, 4]], "expected": False},
            {"args": [[]], "expected": False},
            {"args": [[1, 1, 1]], "expected": True},
            {"args": [[-1, -2, -1]], "expected": True},
        ],
    },
    {
        "slug": "valid-anagram",
        "title": "Valid Anagram",
        "difficulty": "Easy",
        "tags": ["String", "Hash Table", "Sorting"],
        "func_name": "isAnagram",
        "description": "Given two strings s and t, return true if t is an anagram of s. An anagram uses exactly the same characters with the same frequencies, in a different order. Both strings contain lowercase English letters.",
        "examples": [
            {"input": "s = \"anagram\", t = \"nagaram\"", "output": "true"},
            {"input": "s = \"rat\", t = \"car\"", "output": "false"},
        ],
        "constraints": ["1 <= s.length, t.length <= 5 * 10^4", "s and t consist of lowercase English letters"],
        "hints": ["Count the frequency of each character in s.", "Subtract the counts for t and check that nothing remains."],
        "starter_code": "class Solution:\n    def isAnagram(self, s: str, t: str) -> bool:\n        # TODO: return True if t is an anagram of s.\n        return False\n",
        "solution": {
            "approach": ["Different lengths cannot be anagrams.", "Count character frequencies in s.", "Decrement the count for each character in t.", "All counts must be zero at the end."],
            "complexity": "Time O(n), space O(1) for the fixed alphabet, O(n) worst case otherwise",
            "code": "class Solution:\n    def isAnagram(self, s: str, t: str) -> bool:\n        if len(s) != len(t):\n            return False\n        counts = {}\n        for ch in s:\n            counts[ch] = counts.get(ch, 0) + 1\n        for ch in t:\n            if counts.get(ch, 0) == 0:\n                return False\n            counts[ch] -= 1\n        return all(v == 0 for v in counts.values())\n",
        },
        "visible_tests": 2,
        "tests": [
            {"args": ["anagram", "nagaram"], "expected": True},
            {"args": ["rat", "car"], "expected": False},
            {"args": ["", ""], "expected": True},
            {"args": ["ab", "a"], "expected": False},
            {"args": ["aacc", "ccaa"], "expected": True},
        ],
    },
    {
        "slug": "search-insert-position",
        "title": "Search Insert Position",
        "difficulty": "Easy",
        "tags": ["Array", "Binary Search"],
        "func_name": "searchInsert",
        "description": "Given a sorted array of distinct integers nums and a target value target, return the index if the target is found. If not, return where it would be inserted to keep the array sorted. Aim for a logarithmic solution.",
        "examples": [
            {"input": "nums = [1,3,5,6], target = 5", "output": "2"},
            {"input": "nums = [1,3,5,6], target = 2", "output": "1"},
            {"input": "nums = [1,3,5,6], target = 7", "output": "4"},
        ],
        "constraints": ["1 <= nums.length <= 10^4", "-10^4 <= nums[i] <= 10^4", "nums contains distinct values sorted in ascending order", "-10^4 <= target <= 10^4"],
        "hints": ["Binary search for the first element that is greater than or equal to target.", "That index is the answer whether or not the target exists."],
        "starter_code": "from typing import List\n\n\nclass Solution:\n    def searchInsert(self, nums: List[int], target: int) -> int:\n        # TODO: return the index of target, or its insertion point.\n        return 0\n",
        "solution": {
            "approach": ["Binary search the half-open range [lo, hi).", "Move lo right when nums[mid] is below target.", "Move hi left otherwise.", "lo is the first index whose value is at least target."],
            "complexity": "Time O(log n), space O(1)",
            "code": "from typing import List\n\n\nclass Solution:\n    def searchInsert(self, nums: List[int], target: int) -> int:\n        lo, hi = 0, len(nums)\n        while lo < hi:\n            mid = (lo + hi) // 2\n            if nums[mid] < target:\n                lo = mid + 1\n            else:\n                hi = mid\n        return lo\n",
        },
        "visible_tests": 2,
        "tests": [
            {"args": [[1, 3, 5, 6], 5], "expected": 2},
            {"args": [[1, 3, 5, 6], 2], "expected": 1},
            {"args": [[1, 3, 5, 6], 7], "expected": 4},
            {"args": [[1, 3, 5, 6], 0], "expected": 0},
            {"args": [[2, 3, 5], 4], "expected": 2},
        ],
    },
    {
        "slug": "group-anagrams",
        "title": "Group Anagrams",
        "difficulty": "Medium",
        "tags": ["Array", "Hash Table", "String", "Sorting"],
        "func_name": "groupAnagrams",
        "description": "Given an array of strings strs, group the anagrams together. You may return the answer in any order. Two strings are anagrams when their sorted characters match.",
        "examples": [
            {"input": "strs = [\"eat\",\"tea\",\"tan\",\"ate\",\"nat\",\"bat\"]", "output": "[[\"bat\"],[\"nat\",\"tan\"],[\"ate\",\"eat\",\"tea\"]]"},
            {"input": "strs = [\"\"]", "output": "[[\"\"]]"},
        ],
        "constraints": ["1 <= strs.length <= 10^4", "0 <= strs[i].length <= 100", "strs[i] consists of lowercase English letters"],
        "hints": ["Use the sorted string, or the 26-letter count tuple, as a hash key.", "Append each word to the group stored under its key."],
        "starter_code": "from typing import List\n\n\nclass Solution:\n    def groupAnagrams(self, strs: List[str]) -> List[List[str]]:\n        # TODO: group anagrams together in any order.\n        return []\n",
        "solution": {
            "approach": ["Use the sorted characters of each word as a dictionary key.", "Words sharing a key are anagrams of each other.", "Append each word to its key's group.", "Return all groups."],
            "complexity": "Time O(n * k log k) for n words of length k, space O(n * k)",
            "code": "from typing import List\n\n\nclass Solution:\n    def groupAnagrams(self, strs: List[str]) -> List[List[str]]:\n        groups = {}\n        for word in strs:\n            key = tuple(sorted(word))\n            groups.setdefault(key, []).append(word)\n        return list(groups.values())\n",
        },
        "visible_tests": 1,
        "unordered": True,
        "tests": [
            {"args": [["eat", "tea", "tan", "ate", "nat", "bat"]], "expected": [["bat"], ["nat", "tan"], ["ate", "eat", "tea"]]},
            {"args": [[""]], "expected": [[""]]},
            {"args": [["a"]], "expected": [["a"]]},
            {"args": [["ab", "ba", "abc", "cab"]], "expected": [["ab", "ba"], ["abc", "cab"]]},
        ],
    },
    {
        "slug": "top-k-frequent-elements",
        "title": "Top K Frequent Elements",
        "difficulty": "Medium",
        "tags": ["Array", "Hash Table", "Divide and Conquer", "Sorting", "Heap"],
        "func_name": "topKFrequent",
        "description": "Given an integer array nums and an integer k, return the k most frequent elements. You may return the answer in any order, and k is guaranteed to be valid. Aim for better than O(n log n) time.",
        "examples": [
            {"input": "nums = [1,1,1,2,2,3], k = 2", "output": "[1,2]"},
            {"input": "nums = [1], k = 1", "output": "[1]"},
        ],
        "constraints": ["1 <= nums.length <= 10^5", "-10^4 <= nums[i] <= 10^4", "1 <= k <= number of distinct elements"],
        "hints": ["Count frequencies with a hash map first.", "Bucket values by frequency, or heap the counts, to extract the top k."],
        "starter_code": "from typing import List\n\n\nclass Solution:\n    def topKFrequent(self, nums: List[int], k: int) -> List[int]:\n        # TODO: return the k most frequent elements in any order.\n        return []\n",
        "solution": {
            "approach": ["Count frequencies in a hash map.", "Bucket elements by their frequency, from high counts down.", "Collect buckets until k elements are gathered."],
            "complexity": "Time O(n), space O(n)",
            "code": "from typing import List\n\n\nclass Solution:\n    def topKFrequent(self, nums: List[int], k: int) -> List[int]:\n        counts = {}\n        for x in nums:\n            counts[x] = counts.get(x, 0) + 1\n        buckets = [[] for _ in range(len(nums) + 1)]\n        for value, freq in counts.items():\n            buckets[freq].append(value)\n        result = []\n        for freq in range(len(nums), 0, -1):\n            result.extend(buckets[freq])\n            if len(result) == k:\n                break\n        return result[:k]\n",
        },
        "visible_tests": 1,
        "unordered": True,
        "tests": [
            {"args": [[1, 1, 1, 2, 2, 3], 2], "expected": [1, 2]},
            {"args": [[1], 1], "expected": [1]},
            {"args": [[3, 2, 1, 1, 2, 2], 2], "expected": [1, 2]},
            {"args": [[5, 5, 4, 4, 4, 6], 1], "expected": [4]},
        ],
    },
    {
        "slug": "product-of-array-except-self",
        "title": "Product of Array Except Self",
        "difficulty": "Medium",
        "tags": ["Array", "Prefix Sum"],
        "func_name": "productExceptSelf",
        "description": "Given an integer array nums, return an array answer where answer[i] is the product of all elements except nums[i]. You must solve it without division, in time better than the naive product of everything.",
        "examples": [
            {"input": "nums = [1,2,3,4]", "output": "[24,12,8,6]"},
            {"input": "nums = [-1,1,0,-3,3]", "output": "[0,0,9,0,0]"},
        ],
        "constraints": ["2 <= nums.length <= 10^5", "-30 <= nums[i] <= 30", "The product of any prefix or suffix fits in a 32-bit integer"],
        "hints": ["answer[i] is the product of everything left of i times everything right of i.", "Build left products in one pass, then sweep right products into the same array."],
        "starter_code": "from typing import List\n\n\nclass Solution:\n    def productExceptSelf(self, nums: List[int]) -> List[int]:\n        # TODO: return products of all elements except each position.\n        return []\n",
        "solution": {
            "approach": ["First pass: store the product of everything to the left of each index.", "Second pass from the right: multiply by the running right product.", "Update the running product with the original value each step."],
            "complexity": "Time O(n), space O(1) besides the output array",
            "code": "from typing import List\n\n\nclass Solution:\n    def productExceptSelf(self, nums: List[int]) -> List[int]:\n        result = [1] * len(nums)\n        prefix = 1\n        for i, x in enumerate(nums):\n            result[i] = prefix\n            prefix *= x\n        suffix = 1\n        for i in range(len(nums) - 1, -1, -1):\n            result[i] *= suffix\n            suffix *= nums[i]\n        return result\n",
        },
        "visible_tests": 2,
        "tests": [
            {"args": [[1, 2, 3, 4]], "expected": [24, 12, 8, 6]},
            {"args": [[-1, 1, 0, -3, 3]], "expected": [0, 0, 9, 0, 0]},
            {"args": [[2, 3, 4, 5]], "expected": [60, 40, 30, 24]},
            {"args": [[0, 5]], "expected": [5, 0]},
        ],
    },
    {
        "slug": "search-in-rotated-sorted-array",
        "title": "Search in Rotated Sorted Array",
        "difficulty": "Medium",
        "tags": ["Array", "Binary Search"],
        "func_name": "search",
        "description": "There is an integer array nums sorted in ascending order, rotated at an unknown pivot. All values are unique. Given the rotated array and a target, return its index or -1. Aim for logarithmic time: at each step one half is normally sorted.",
        "examples": [
            {"input": "nums = [4,5,6,7,0,1,2], target = 0", "output": "4"},
            {"input": "nums = [4,5,6,7,0,1,2], target = 3", "output": "-1"},
        ],
        "constraints": ["1 <= nums.length <= 5000", "-10^4 <= nums[i] <= 10^4", "All values of nums are unique", "nums is an ascending array rotated at some pivot, possibly not rotated", "-10^4 <= target <= 10^4"],
        "hints": ["At each mid, one side of the array is sorted; check whether target lies inside the sorted side.", "If target lies in the sorted side, search there; otherwise search the other side."],
        "starter_code": "from typing import List\n\n\nclass Solution:\n    def search(self, nums: List[int], target: int) -> int:\n        # TODO: return the index of target in the rotated array, or -1.\n        return -1\n",
        "solution": {
            "approach": ["Compare nums[mid] with the left end to find which half is sorted.", "Check whether target lies between the sorted half's endpoints.", "Discard the half that cannot contain target and repeat."],
            "complexity": "Time O(log n), space O(1)",
            "code": "from typing import List\n\n\nclass Solution:\n    def search(self, nums: List[int], target: int) -> int:\n        lo, hi = 0, len(nums) - 1\n        while lo <= hi:\n            mid = (lo + hi) // 2\n            if nums[mid] == target:\n                return mid\n            if nums[lo] <= nums[mid]:\n                if nums[lo] <= target < nums[mid]:\n                    hi = mid - 1\n                else:\n                    lo = mid + 1\n            else:\n                if nums[mid] < target <= nums[hi]:\n                    lo = mid + 1\n                else:\n                    hi = mid - 1\n        return -1\n",
        },
        "visible_tests": 2,
        "tests": [
            {"args": [[4, 5, 6, 7, 0, 1, 2], 0], "expected": 4},
            {"args": [[4, 5, 6, 7, 0, 1, 2], 3], "expected": -1},
            {"args": [[1], 0], "expected": -1},
            {"args": [[5, 1, 3], 5], "expected": 0},
            {"args": [[1, 2, 3, 4], 4], "expected": 3},
        ],
    },
    {
        "slug": "coin-change",
        "title": "Coin Change",
        "difficulty": "Medium",
        "tags": ["Array", "Dynamic Programming", "Breadth-First Search"],
        "func_name": "coinChange",
        "description": "You are given coins of certain denominations and a total amount. Return the fewest number of coins needed to make up the amount. If it is not possible, return -1. You may assume unlimited coins of each denomination.",
        "examples": [
            {"input": "coins = [1,2,5], amount = 11", "output": "3", "explanation": "11 = 5 + 5 + 1"},
            {"input": "coins = [2], amount = 3", "output": "-1"},
            {"input": "coins = [1], amount = 0", "output": "0"},
        ],
        "constraints": ["1 <= coins.length <= 12", "1 <= coins[i] <= 2^31 - 1", "0 <= amount <= 10^4"],
        "hints": ["Let dp[x] be the fewest coins for amount x; try every coin as the last coin used.", "dp[x] = 1 + min(dp[x - c]) over coins c that fit, with dp[0] = 0."],
        "starter_code": "from typing import List\n\n\nclass Solution:\n    def coinChange(self, coins: List[int], amount: int) -> int:\n        # TODO: return the fewest coins for amount, or -1.\n        return -1\n",
        "solution": {
            "approach": ["dp[x] stores the fewest coins needed for amount x, starting unreachable except dp[0] = 0.", "For each amount, try each coin as the last coin added.", "Take one plus the best reachable smaller amount.", "Return -1 when the target stays unreachable."],
            "complexity": "Time O(amount * coins), space O(amount)",
            "code": "from typing import List\n\n\nclass Solution:\n    def coinChange(self, coins: List[int], amount: int) -> int:\n        unreachable = amount + 1\n        dp = [unreachable] * (amount + 1)\n        dp[0] = 0\n        for x in range(1, amount + 1):\n            for c in coins:\n                if x - c >= 0:\n                    dp[x] = min(dp[x], dp[x - c] + 1)\n        return dp[amount] if dp[amount] != unreachable else -1\n",
        },
        "visible_tests": 2,
        "tests": [
            {"args": [[1, 2, 5], 11], "expected": 3},
            {"args": [[2], 3], "expected": -1},
            {"args": [[1], 0], "expected": 0},
            {"args": [[2, 5], 7], "expected": 2},
            {"args": [[1, 3, 4], 6], "expected": 2},
        ],
    },
    {
        "slug": "number-of-islands",
        "title": "Number of Islands",
        "difficulty": "Medium",
        "tags": ["Array", "Depth-First Search", "Breadth-First Search", "Matrix"],
        "func_name": "numIslands",
        "description": "Given an m by n grid of characters 1 (land) and 0 (water), count the islands. An island is formed by connecting land cells horizontally or vertically. Diagonal connections do not count.",
        "examples": [
            {"input": "grid = [[\"1\",\"1\",\"0\"],[\"1\",\"0\",\"0\"],[\"0\",\"0\",\"1\"]]", "output": "2"},
            {"input": "grid = [[\"1\",\"1\"],[\"1\",\"1\"]]", "output": "1"},
        ],
        "constraints": ["1 <= m, n <= 300", "grid[i][j] is 1 or 0"],
        "hints": ["When you find an unvisited land cell, flood fill its whole island and count one.", "Mark cells visited (or flip them to 0) during the flood so they are counted once."],
        "starter_code": "from typing import List\n\n\nclass Solution:\n    def numIslands(self, grid: List[List[str]]) -> int:\n        # TODO: count islands of land connected horizontally and vertically.\n        return 0\n",
        "solution": {
            "approach": ["Scan every cell looking for unvisited land.", "On finding land, count one island and flood fill from it.", "Flood fill marks connected land so the island is counted once."],
            "complexity": "Time O(m * n), space O(m * n) worst case for the stack",
            "code": "from typing import List\n\n\nclass Solution:\n    def numIslands(self, grid: List[List[str]]) -> int:\n        if not grid:\n            return 0\n        rows, cols = len(grid), len(grid[0])\n        count = 0\n        for r in range(rows):\n            for c in range(cols):\n                if grid[r][c] != '1':\n                    continue\n                count += 1\n                stack = [(r, c)]\n                grid[r][c] = '0'\n                while stack:\n                    x, y = stack.pop()\n                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):\n                        nx, ny = x + dx, y + dy\n                        if 0 <= nx < rows and 0 <= ny < cols and grid[nx][ny] == '1':\n                            grid[nx][ny] = '0'\n                            stack.append((nx, ny))\n        return count\n",
        },
        "visible_tests": 2,
        "tests": [
            {"args": [[["1", "1", "0"], ["1", "0", "0"], ["0", "0", "1"]]], "expected": 2},
            {"args": [[["1", "1"], ["1", "1"]]], "expected": 1},
            {"args": [[["0"]]], "expected": 0},
            {"args": [[["1", "0", "1"], ["0", "1", "0"], ["1", "0", "1"]]], "expected": 5},
        ],
    },
    {
        "slug": "trapping-rain-water",
        "title": "Trapping Rain Water",
        "difficulty": "Hard",
        "tags": ["Array", "Two Pointers", "Dynamic Programming", "Stack"],
        "func_name": "trap",
        "description": "Given n non-negative integers representing an elevation map where each bar has width 1, compute how much water it can trap after raining. Water level at a position is set by the smaller of the tallest bars on its left and right.",
        "examples": [
            {"input": "height = [0,1,0,2,1,0,1,3,2,1,2,1]", "output": "6"},
            {"input": "height = [4,2,0,3,2,5]", "output": "9"},
        ],
        "constraints": ["n == height.length", "0 <= n <= 2 * 10^4", "0 <= height[i] <= 10^5"],
        "hints": ["Water above a bar is bounded by the shorter of the left and right maxima.", "Two pointers move from both ends, always advancing the side with the smaller maximum."],
        "starter_code": "from typing import List\n\n\nclass Solution:\n    def trap(self, height: List[int]) -> int:\n        # TODO: return the amount of trapped rain water.\n        return 0\n",
        "solution": {
            "approach": ["Keep left and right pointers with their running maxima.", "The side with the smaller maximum bounds the water level.", "Advance that pointer and add max - height when positive.", "Stop when the pointers meet."],
            "complexity": "Time O(n), space O(1)",
            "code": "from typing import List\n\n\nclass Solution:\n    def trap(self, height: List[int]) -> int:\n        left, right = 0, len(height) - 1\n        left_max = right_max = 0\n        water = 0\n        while left < right:\n            if height[left] < height[right]:\n                left_max = max(left_max, height[left])\n                water += left_max - height[left]\n                left += 1\n            else:\n                right_max = max(right_max, height[right])\n                water += right_max - height[right]\n                right -= 1\n        return water\n",
        },
        "visible_tests": 2,
        "tests": [
            {"args": [[0, 1, 0, 2, 1, 0, 1, 3, 2, 1, 2, 1]], "expected": 6},
            {"args": [[4, 2, 0, 3, 2, 5]], "expected": 9},
            {"args": [[3, 0, 0, 2, 0, 4]], "expected": 10},
            {"args": [[]], "expected": 0},
            {"args": [[5, 4, 3, 2, 1]], "expected": 0},
        ],
    },
    {
        "slug": "median-of-two-sorted-arrays",
        "title": "Median of Two Sorted Arrays",
        "difficulty": "Hard",
        "tags": ["Array", "Binary Search", "Divide and Conquer"],
        "func_name": "findMedianSortedArrays",
        "description": "Given two sorted arrays nums1 and nums2, return the median of the combined sorted array. The overall runtime should be logarithmic in the smaller array. At most one of the arrays may be empty.",
        "examples": [
            {"input": "nums1 = [1,3], nums2 = [2]", "output": "2.0"},
            {"input": "nums1 = [1,2], nums2 = [3,4]", "output": "2.5"},
        ],
        "constraints": ["0 <= nums1.length, nums2.length <= 1000", "1 <= nums1.length + nums2.length <= 2000", "-10^6 <= nums1[i], nums2[i] <= 10^6"],
        "hints": ["Binary search a partition of the smaller array so the left halves hold half the elements.", "A correct partition has every left-half value at most every right-half value."],
        "starter_code": "from typing import List\n\n\nclass Solution:\n    def findMedianSortedArrays(self, nums1: List[int], nums2: List[int]) -> float:\n        # TODO: return the median of the two sorted arrays.\n        return 0.0\n",
        "solution": {
            "approach": ["Binary search how many elements of the smaller array belong in the left partition.", "The rest of the left partition comes from the larger array.", "Discard partitions where a left value exceeds a right value.", "Median comes from the largest left values (and smallest right value when the total is odd)."],
            "complexity": "Time O(log(min(m, n))), space O(1)",
            "code": "from typing import List\n\n\nclass Solution:\n    def findMedianSortedArrays(self, nums1: List[int], nums2: List[int]) -> float:\n        if len(nums1) > len(nums2):\n            nums1, nums2 = nums2, nums1\n        m, n = len(nums1), len(nums2)\n        lo, hi = 0, m\n        while lo <= hi:\n            i = (lo + hi) // 2\n            j = (m + n + 1) // 2 - i\n            left1 = nums1[i - 1] if i > 0 else float('-inf')\n            right1 = nums1[i] if i < m else float('inf')\n            left2 = nums2[j - 1] if j > 0 else float('-inf')\n            right2 = nums2[j] if j < n else float('inf')\n            if left1 <= right2 and left2 <= right1:\n                if (m + n) % 2 == 1:\n                    return float(max(left1, left2))\n                return (max(left1, left2) + min(right1, right2)) / 2.0\n            if left1 > right2:\n                hi = i - 1\n            else:\n                lo = i + 1\n        return 0.0\n",
        },
        "visible_tests": 2,
        "tests": [
            {"args": [[1, 3], [2]], "expected": 2.0},
            {"args": [[1, 2], [3, 4]], "expected": 2.5},
            {"args": [[], [1]], "expected": 1.0},
            {"args": [[2], []], "expected": 2.0},
            {"args": [[1, 4, 7], [2, 3, 5, 6]], "expected": 4.0},
        ],
    },
    {
        "slug": "minimum-window-substring",
        "title": "Minimum Window Substring",
        "difficulty": "Hard",
        "tags": ["String", "Hash Table", "Sliding Window"],
        "func_name": "minWindow",
        "description": "Given strings s and t, return the minimum window substring of s that contains every character of t, including duplicates. If no such window exists, return the empty string. Letters are case-sensitive.",
        "examples": [
            {"input": "s = \"ADOBECODEBANC\", t = \"ABC\"", "output": "\"BANC\""},
            {"input": "s = \"a\", t = \"a\"", "output": "\"a\""},
            {"input": "s = \"a\", t = \"aa\"", "output": "\"\""},
        ],
        "constraints": ["1 <= m, n <= 10^5", "s contains uppercase and lowercase English letters", "t contains uppercase and lowercase English letters"],
        "hints": ["Slide a right pointer, counting matches of needed characters until the window covers t.", "Then shrink from the left as far as possible while still covering t, recording the best window."],
        "starter_code": "class Solution:\n    def minWindow(self, s: str, t: str) -> str:\n        # TODO: return the smallest window of s covering all characters of t.\n        return \"\"\n",
        "solution": {
            "approach": ["Count how many of each character t requires.", "Expand the right edge, tracking how many required characters are satisfied.", "While satisfied, record the window and shrink from the left.", "Return the shortest recorded window or an empty string."],
            "complexity": "Time O(m + n), space O(alphabet)",
            "code": "class Solution:\n    def minWindow(self, s: str, t: str) -> str:\n        if not t:\n            return \"\"\n        need = {}\n        for ch in t:\n            need[ch] = need.get(ch, 0) + 1\n        required = len(need)\n        formed = 0\n        window = {}\n        left = 0\n        best_len = None\n        best_left = 0\n        for right, ch in enumerate(s):\n            window[ch] = window.get(ch, 0) + 1\n            if ch in need and window[ch] == need[ch]:\n                formed += 1\n            while formed == required:\n                length = right - left + 1\n                if best_len is None or length < best_len:\n                    best_len = length\n                    best_left = left\n                out = s[left]\n                window[out] -= 1\n                if out in need and window[out] < need[out]:\n                    formed -= 1\n                left += 1\n        if best_len is None:\n            return \"\"\n        return s[best_left:best_left + best_len]\n",
        },
        "visible_tests": 2,
        "tests": [
            {"args": ["ADOBECODEBANC", "ABC"], "expected": "BANC"},
            {"args": ["a", "a"], "expected": "a"},
            {"args": ["a", "aa"], "expected": ""},
            {"args": ["ab", "b"], "expected": "b"},
            {"args": ["aaabbb", "aab"], "expected": "aab"},
        ],
    },
    {
        "slug": "longest-valid-parentheses",
        "title": "Longest Valid Parentheses",
        "difficulty": "Hard",
        "tags": ["String", "Dynamic Programming", "Stack"],
        "func_name": "longestValidParentheses",
        "description": "Given a string s containing only parentheses, return the length of the longest valid, correctly balanced substring.",
        "examples": [
            {"input": "s = \")()())\"", "output": "4"},
            {"input": "s = \"(()\"", "output": "2"},
        ],
        "constraints": ["0 <= s.length <= 3 * 10^4", "s[i] is ( or )"],
        "hints": ["A stack can store indices of unmatched opening brackets, seeded with a barrier index.", "When a pair matches, the valid length is the distance to the previous unmatched index."],
        "starter_code": "class Solution:\n    def longestValidParentheses(self, s: str) -> int:\n        # TODO: return the length of the longest valid parentheses substring.\n        return 0\n",
        "solution": {
            "approach": ["Seed a stack with -1 as a barrier before the string.", "Push indices of opening brackets.", "On a closing bracket, pop once and measure the distance to the new top.", "If the stack empties on a closing bracket, push it as the new barrier."],
            "complexity": "Time O(n), space O(n)",
            "code": "class Solution:\n    def longestValidParentheses(self, s: str) -> int:\n        stack = [-1]\n        best = 0\n        for i, ch in enumerate(s):\n            if ch == '(':\n                stack.append(i)\n            else:\n                stack.pop()\n                if not stack:\n                    stack.append(i)\n                else:\n                    best = max(best, i - stack[-1])\n        return best\n",
        },
        "visible_tests": 2,
        "tests": [
            {"args": [")()())"], "expected": 4},
            {"args": ["(()"], "expected": 2},
            {"args": [""], "expected": 0},
            {"args": ["()(("], "expected": 2},
            {"args": ["(()())"], "expected": 6},
        ],
    },
]


def _is_valid_problem(problem: object) -> bool:
    if not isinstance(problem, dict):
        return False
    required = ("slug", "title", "difficulty", "func_name", "description", "starter_code", "solution", "tests")
    if any(not problem.get(key) for key in required):
        return False
    if problem["difficulty"] not in DIFFICULTIES:
        return False
    solution = problem.get("solution")
    return isinstance(solution, dict) and bool(solution.get("code")) and isinstance(problem.get("tests"), list) and len(problem["tests"]) > 0


def load_problems(extra_path=None) -> list[dict]:
    """Built-in problems plus optional JSON-indexed problems (external wins by slug)."""
    problems = {problem["slug"]: problem for problem in BUILTIN_PROBLEMS if _is_valid_problem(problem)}
    path = extra_path if extra_path is not None else settings.problems_json_path
    candidates = [path] if path else []
    if ROOT / "data" / "problems.json" not in candidates:
        candidates.append(ROOT / "data" / "problems.json")
    loaded: dict[str, dict] = {}
    for candidate in candidates:
        try:
            if candidate and candidate.exists():
                data = json.loads(candidate.read_text(encoding="utf-8"))
                entries = data.get("problems") if isinstance(data, dict) else data
                if isinstance(entries, list):
                    for entry in entries:
                        if _is_valid_problem(entry):
                            loaded[entry["slug"]] = entry
                break
        except (OSError, json.JSONDecodeError):
            continue
    problems.update(loaded)
    return sorted(problems.values(), key=lambda p: (DIFFICULTIES.index(p["difficulty"]), p["title"]))


PROBLEMS: list[dict] = load_problems()
_BY_SLUG = {problem["slug"]: problem for problem in PROBLEMS}


def get_problem(slug: str) -> dict | None:
    return _BY_SLUG.get(slug)


def list_problems(difficulty: str | None = None, tag: str | None = None, query: str | None = None) -> list[dict]:
    results = PROBLEMS
    if difficulty and difficulty != "All":
        results = [p for p in results if p["difficulty"].lower() == difficulty.lower()]
    if tag:
        results = [p for p in results if tag.lower() in [t.lower() for t in p.get("tags", [])]]
    if query:
        needle = query.lower()
        results = [p for p in results if needle in p["title"].lower() or needle in p["slug"].lower() or any(needle in t.lower() for t in p.get("tags", []))]
    return results


def problems_for_difficulty(difficulty_label: str) -> list[dict]:
    return [p for p in PROBLEMS if p["difficulty"] == difficulty_label]


def public_problem(problem: dict, include_solution: bool = False) -> dict:
    visible_count = int(problem.get("visible_tests", 2))
    result = {
        "id": problem["slug"],
        "slug": problem["slug"],
        "title": problem["title"],
        "difficulty": problem["difficulty"],
        "tags": problem.get("tags", []),
        "func_name": problem["func_name"],
        "description": problem["description"],
        "examples": problem.get("examples", []),
        "constraints": problem.get("constraints", []),
        "starter_code": problem["starter_code"],
        "visible_tests": [
            {"args": test["args"], "expected": test["expected"]}
            for test in problem["tests"][:visible_count]
        ],
        "total_tests": len(problem["tests"]),
    }
    if include_solution:
        result["solution"] = problem["solution"]
        result["hints"] = problem.get("hints", [])
    return result


def summary_problem(problem: dict) -> dict:
    return {
        "id": problem["slug"],
        "slug": problem["slug"],
        "title": problem["title"],
        "difficulty": problem["difficulty"],
        "tags": problem.get("tags", []),
        "func_name": problem["func_name"],
    }
