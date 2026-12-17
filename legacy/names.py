from __future__ import print_function


class Bob:
    pass


def py_name(self):
    result = []
    for item in globals():
        if globals()[item] is self:
            result.append(item)
    return result


bob = "fred"
fred = Bob()
james = 1
barry = 1
print(py_name(bob))
print(py_name(fred))
print(py_name(james))
