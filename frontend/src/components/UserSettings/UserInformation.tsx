import {
  Box,
  Button,
  Container,
  Flex,
  FormControl,
  FormErrorMessage,
  FormLabel,
  Heading,
  Input,
  Select,
  SimpleGrid,
  Text,
  useColorModeValue,
} from "@chakra-ui/react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import { type SubmitHandler, useForm } from "react-hook-form"

import { type ApiError, type UserUpdateMe, UsersService } from "../../client"
import useAuth from "../../hooks/useAuth"
import useCustomToast from "../../hooks/useCustomToast"
import { countries } from "../../lib/countries"

// The fields a user may amend about themselves. The address is the login and
// is shown but not editable; the roles are administrative and not shown here.
const fields: Array<{
  name: keyof UserUpdateMe
  label: string
  required?: boolean
  maxLength: number
}> = [
  { name: "first_name", label: "First name", required: true, maxLength: 100 },
  { name: "last_name", label: "Last name", required: true, maxLength: 100 },
  { name: "phone", label: "Phone number", maxLength: 40 },
  { name: "organisation", label: "Organisation", maxLength: 200 },
]

const UserInformation = () => {
  const queryClient = useQueryClient()
  const color = useColorModeValue("inherit", "ui.light")
  const showToast = useCustomToast()
  const [editMode, setEditMode] = useState(false)
  const { user: currentUser } = useAuth()
  const {
    register,
    handleSubmit,
    reset,
    watch,
    formState: { isSubmitting, errors, isDirty },
  } = useForm<UserUpdateMe>({
    mode: "onBlur",
    criteriaMode: "all",
    defaultValues: {
      first_name: currentUser?.first_name ?? "",
      last_name: currentUser?.last_name ?? "",
      phone: currentUser?.phone ?? "",
      organisation: currentUser?.organisation ?? "",
      country: currentUser?.country ?? "",
    },
  })

  const toggleEditMode = () => {
    setEditMode(!editMode)
  }

  const mutation = useMutation({
    mutationFn: (data: UserUpdateMe) =>
      UsersService.updateUserMe({ requestBody: data }),
    onSuccess: () => {
      showToast("Success!", "Your details have been updated.", "success")
      setEditMode(false)
    },
    onError: (err: ApiError) => {
      const errDetail = (err.body as any)?.detail
      showToast("Something went wrong.", `${errDetail}`, "error")
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ["currentUser"] })
    },
  })

  const onSubmit: SubmitHandler<UserUpdateMe> = async (data) => {
    // Empty optional fields are sent as null so they clear rather than persist.
    mutation.mutate({
      ...data,
      phone: data.phone || null,
      organisation: data.organisation || null,
    })
  }

  const onCancel = () => {
    reset()
    toggleEditMode()
  }

  const memberSince = currentUser?.created_at
    ? new Date(currentUser.created_at).toLocaleDateString(undefined, {
        year: "numeric",
        month: "long",
      })
    : null

  return (
    <>
      <Container maxW="full">
        <Heading size="sm" py={4}>
          My details
        </Heading>
        <Box
          w={{ sm: "full", md: "60%" }}
          as="form"
          onSubmit={handleSubmit(onSubmit)}
        >
          <FormControl>
            <FormLabel color={color}>Email</FormLabel>
            <Text size="md" py={2}>
              {currentUser?.username}
            </Text>
          </FormControl>

          <SimpleGrid columns={{ base: 1, md: 2 }} spacing={4} mt={4}>
            {fields.map((field) => (
              <FormControl key={field.name} isInvalid={!!errors[field.name]}>
                <FormLabel color={color} htmlFor={field.name}>
                  {field.label}
                </FormLabel>
                {editMode ? (
                  <Input
                    id={field.name}
                    {...register(field.name, {
                      required: field.required
                        ? `${field.label} is required`
                        : false,
                      maxLength: {
                        value: field.maxLength,
                        message: "Too long",
                      },
                    })}
                    type="text"
                    size="md"
                  />
                ) : (
                  <Text
                    size="md"
                    py={2}
                    color={!currentUser?.[field.name] ? "ui.dim" : "inherit"}
                  >
                    {currentUser?.[field.name] || "Not given"}
                  </Text>
                )}
                {errors[field.name] && (
                  <FormErrorMessage>
                    {errors[field.name]?.message}
                  </FormErrorMessage>
                )}
              </FormControl>
            ))}

            <FormControl isInvalid={!!errors.country}>
              <FormLabel color={color} htmlFor="country">
                Country
              </FormLabel>
              {editMode ? (
                <Select
                  id="country"
                  placeholder="Choose a country"
                  {...register("country", { required: "Country is required" })}
                >
                  {countries.map((name) => (
                    <option key={name} value={name}>
                      {name}
                    </option>
                  ))}
                </Select>
              ) : (
                <Text
                  size="md"
                  py={2}
                  color={!currentUser?.country ? "ui.dim" : "inherit"}
                >
                  {currentUser?.country || "Not given"}
                </Text>
              )}
              {errors.country && (
                <FormErrorMessage>{errors.country.message}</FormErrorMessage>
              )}
            </FormControl>

            {memberSince && (
              <FormControl>
                <FormLabel color={color}>Member since</FormLabel>
                <Text size="md" py={2}>
                  {memberSince}
                </Text>
              </FormControl>
            )}
          </SimpleGrid>

          <Flex mt={6} gap={3}>
            <Button
              variant="primary"
              onClick={editMode ? undefined : toggleEditMode}
              type={editMode ? "submit" : "button"}
              isLoading={editMode ? isSubmitting : false}
              isDisabled={editMode ? !isDirty || !watch("first_name") : false}
            >
              {editMode ? "Save" : "Edit"}
            </Button>
            {editMode && (
              <Button onClick={onCancel} isDisabled={isSubmitting}>
                Cancel
              </Button>
            )}
          </Flex>
        </Box>
      </Container>
    </>
  )
}

export default UserInformation
