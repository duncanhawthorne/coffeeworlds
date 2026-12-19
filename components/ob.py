from typing import Any


class Ob:
    def __init__(self, x: Any = 0, y: Any = 0) -> None:
        self.x = x
        self.y = y

    def __getitem__(self, number: int) -> Any:
        if number == 0:
            return self.x
        if number == 1:
            return self.y
        if number == 2:
            try:
                self.z
                return self.z
            except AttributeError:
                # print "fail"
                return "garbage"
            # return self.z
        if number > 2:
            return "garbage"  # need to learn how to raise errors

    def __setitem__(self, number: int, result: Any) -> None:
        if number == 0:
            self.x = result
        if number == 1:
            self.y = result
        if number == 2:
            self.z = result

    def __len__(self) -> int:
        # return 2
        count = 0
        while True:
            # print self[count]
            if self[count] != "garbage" and self[count] is not None:
                # self[count]
                count += 1
            else:
                return count
        return count

    # 	count = 0
    # 	try:
    # 		while True:
    # 			self[count]
    # 			count +=1
    # 	except:
    # 		return count
