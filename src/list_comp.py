order= {
    "customer": "Sara",
    "items": [
        {"name": "Book", "price": 10},
        {"name": "Pen", "price": 2},
    ],
}

print(order["customer"])

print(order["items"][0]["name"])


'''
This is slicing, in second print i have sliced items 0th and then pulled the first element from it.
'''

