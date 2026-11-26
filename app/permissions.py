def can_manage(user, course):
    return user.is_authenticated and (user.is_staff or course.teacher_id == user.id)
