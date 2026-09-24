import {
  Button,
  Checkbox,
  FormControl,
  FormErrorMessage,
  FormLabel,
  Input,
  Modal,
  ModalBody,
  ModalCloseButton,
  ModalContent,
  ModalFooter,
  ModalHeader,
  ModalOverlay,
  Stack,
  Text,
} from "@chakra-ui/react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { type SubmitHandler, useForm } from "react-hook-form"

import { type ApiError, type UserPublic, UsersService } from "../../client"
import useCustomToast from "../../hooks/useCustomToast"
import { confirmPasswordRules, passwordRules } from "../../utils"

interface EditUserProps {
  user: UserPublic
  isOpen: boolean
  onClose: () => void
}

// What the dialog collects. The roles are a single checkbox because the
// platform has two roles and every account holds "user".
interface UserEditForm {
  password: string
  confirm_password: string
  is_admin: boolean
  is_active: boolean
  renew: boolean
}

const EditUser = ({ user, isOpen, onClose }: EditUserProps) => {
  const queryClient = useQueryClient()
  const showToast = useCustomToast()

  const {
    register,
    handleSubmit,
    reset,
    getValues,
    formState: { errors, isSubmitting, isDirty },
  } = useForm<UserEditForm>({
    mode: "onBlur",
    criteriaMode: "all",
    defaultValues: {
      password: "",
      confirm_password: "",
      is_admin: (user.roles ?? "").includes("admin"),
      is_active: user.is_active ?? true,
      renew: false,
    },
  })

  const mutation = useMutation({
    mutationFn: (data: UserEditForm) =>
      UsersService.updateUser({
        username: user.username,
        requestBody: {
          password: data.password || null,
          roles: data.is_admin ? ["admin", "user"] : ["user"],
          is_active: data.is_active,
          renew: data.renew,
        },
      }),
    onSuccess: () => {
      showToast("Success!", "User updated successfully.", "success")
      onClose()
    },
    onError: (err: ApiError) => {
      const errDetail = (err.body as any)?.detail
      showToast("Something went wrong.", `${errDetail}`, "error")
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ["users"] })
    },
  })

  const onSubmit: SubmitHandler<UserEditForm> = async (data) => {
    mutation.mutate(data)
  }

  const onCancel = () => {
    reset()
    onClose()
  }

  const name = [user.first_name, user.last_name].filter(Boolean).join(" ")

  return (
    <>
      <Modal
        isOpen={isOpen}
        onClose={onClose}
        size={{ base: "sm", md: "md" }}
        isCentered
      >
        <ModalOverlay />
        <ModalContent as="form" onSubmit={handleSubmit(onSubmit)}>
          <ModalHeader>Edit User</ModalHeader>
          <ModalCloseButton />
          <ModalBody pb={6}>
            <Text fontWeight="500">{name || user.username}</Text>
            <Text fontSize="sm" color="ui.dim" mb={4}>
              {user.username}
            </Text>

            <Stack spacing={3}>
              <Checkbox {...register("is_admin")} colorScheme="teal">
                Administrator
              </Checkbox>
              <Checkbox {...register("is_active")} colorScheme="teal">
                Active
              </Checkbox>
              <Checkbox {...register("renew")} colorScheme="teal">
                Renew the account, restarting its age
              </Checkbox>
            </Stack>

            <FormControl mt={5} isInvalid={!!errors.password}>
              <FormLabel htmlFor="password">Set a new password</FormLabel>
              <Input
                id="password"
                {...register("password", passwordRules(false))}
                placeholder="Leave blank to keep the current password"
                type="password"
              />
              {errors.password && (
                <FormErrorMessage>{errors.password.message}</FormErrorMessage>
              )}
            </FormControl>
            <FormControl mt={4} isInvalid={!!errors.confirm_password}>
              <FormLabel htmlFor="confirm_password">
                Confirm the new password
              </FormLabel>
              <Input
                id="confirm_password"
                {...register(
                  "confirm_password",
                  confirmPasswordRules(getValues, false),
                )}
                placeholder="Repeat the new password"
                type="password"
              />
              {errors.confirm_password && (
                <FormErrorMessage>
                  {errors.confirm_password.message}
                </FormErrorMessage>
              )}
            </FormControl>
          </ModalBody>

          <ModalFooter gap={3}>
            <Button
              variant="primary"
              type="submit"
              isLoading={isSubmitting}
              isDisabled={!isDirty}
            >
              Save
            </Button>
            <Button onClick={onCancel}>Cancel</Button>
          </ModalFooter>
        </ModalContent>
      </Modal>
    </>
  )
}

export default EditUser
