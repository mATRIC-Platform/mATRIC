import {
    Button,
    Checkbox,
    Container,
    Flex,
    FormControl,
    FormErrorMessage,
    FormLabel,
    HStack,
    IconButton,
    Image,
    Input,
    InputGroup,
    InputRightElement,
    Link,
    Select,
    Text,
    useBoolean,
} from "@chakra-ui/react"
import {
    Link as RouterLink,
    createFileRoute,
    redirect,
} from "@tanstack/react-router"
import { type SubmitHandler, useForm } from "react-hook-form"
import { FiEye, FiEyeOff } from "react-icons/fi"

import Logo from "/assets/images/logo.png"
import type { UserRegister } from "../client"
import useAuth, { isLoggedIn } from "../hooks/useAuth"
import { countries } from "../lib/countries"
import { emailPattern, passwordRules } from "../utils"

export const Route = createFileRoute("/signup")({
    component: SignUp,
    beforeLoad: async () => {
        if (isLoggedIn()) {
            throw redirect({
                to: "/",
            })
        }
    },
})

// The privacy notice the acknowledgement points at. A terms of service page
// can be added alongside it when one exists.
const PRIVACY_URL = "https://www.bristol.ac.uk/secretary/data-protection/privacy-notices/"

interface UserRegisterForm extends UserRegister {
    acknowledged: boolean
}

function SignUp() {
    const { signUpMutation } = useAuth()
    const [showPassword, setShowPassword] = useBoolean(false)
    const {
        register,
        handleSubmit,
        formState: { errors, isSubmitting },
    } = useForm<UserRegisterForm>({
        mode: "onBlur",
        criteriaMode: "all",
        defaultValues: {
            first_name: "",
            last_name: "",
            email: "",
            phone: "",
            organisation: "",
            country: "",
            password: "",
            acknowledged: false,
        },
    })

    const onSubmit: SubmitHandler<UserRegisterForm> = (data) => {
        const { acknowledged: _acknowledged, ...account } = data
        signUpMutation.mutate(account)
    }

    return (
        <>
            <Flex flexDir={{ base: "column", md: "row" }} justify="center" minH="100vh" py={8}>
                <Container
                    as="form"
                    onSubmit={handleSubmit(onSubmit)}
                    maxW="md"
                    alignItems="stretch"
                    justifyContent="center"
                    gap={4}
                    centerContent
                >
                    <Image
                        src={Logo}
                        alt="mATRIC"
                        height="auto"
                        maxW="2xs"
                        alignSelf="center"
                        mb={4}
                    />
                    <HStack align="flex-start" spacing={3}>
                        <FormControl id="first_name" isInvalid={!!errors.first_name}>
                            <FormLabel htmlFor="first_name" srOnly>
                                First name
                            </FormLabel>
                            <Input
                                id="first_name"
                                {...register("first_name", {
                                    required: "First name is required",
                                    maxLength: { value: 100, message: "Too long" },
                                })}
                                placeholder="First name"
                                autoComplete="given-name"
                            />
                            {errors.first_name && (
                                <FormErrorMessage>{errors.first_name.message}</FormErrorMessage>
                            )}
                        </FormControl>
                        <FormControl id="last_name" isInvalid={!!errors.last_name}>
                            <FormLabel htmlFor="last_name" srOnly>
                                Last name
                            </FormLabel>
                            <Input
                                id="last_name"
                                {...register("last_name", {
                                    required: "Last name is required",
                                    maxLength: { value: 100, message: "Too long" },
                                })}
                                placeholder="Last name"
                                autoComplete="family-name"
                            />
                            {errors.last_name && (
                                <FormErrorMessage>{errors.last_name.message}</FormErrorMessage>
                            )}
                        </FormControl>
                    </HStack>
                    <FormControl id="email" isInvalid={!!errors.email}>
                        <FormLabel htmlFor="email" srOnly>
                            Email
                        </FormLabel>
                        <Input
                            id="email"
                            {...register("email", {
                                required: "Email is required",
                                pattern: emailPattern,
                            })}
                            placeholder="Email"
                            type="email"
                            autoComplete="email"
                        />
                        {errors.email && (
                            <FormErrorMessage>{errors.email.message}</FormErrorMessage>
                        )}
                    </FormControl>
                    <HStack align="flex-start" spacing={3}>
                        <FormControl id="phone" isInvalid={!!errors.phone}>
                            <FormLabel htmlFor="phone" srOnly>
                                Phone number
                            </FormLabel>
                            <Input
                                id="phone"
                                {...register("phone", {
                                    maxLength: { value: 40, message: "Too long" },
                                })}
                                placeholder="Phone number (optional)"
                                type="tel"
                                autoComplete="tel"
                            />
                            {errors.phone && (
                                <FormErrorMessage>{errors.phone.message}</FormErrorMessage>
                            )}
                        </FormControl>
                        <FormControl id="organisation" isInvalid={!!errors.organisation}>
                            <FormLabel htmlFor="organisation" srOnly>
                                Organisation
                            </FormLabel>
                            <Input
                                id="organisation"
                                {...register("organisation", {
                                    maxLength: { value: 200, message: "Too long" },
                                })}
                                placeholder="Organisation (optional)"
                                autoComplete="organization"
                            />
                            {errors.organisation && (
                                <FormErrorMessage>{errors.organisation.message}</FormErrorMessage>
                            )}
                        </FormControl>
                    </HStack>
                    <FormControl id="country" isInvalid={!!errors.country}>
                        <FormLabel htmlFor="country" srOnly>
                            Country
                        </FormLabel>
                        <Select
                            id="country"
                            placeholder="Country"
                            {...register("country", { required: "Country is required" })}
                            autoComplete="country-name"
                        >
                            {countries.map((name) => (
                                <option key={name} value={name}>
                                    {name}
                                </option>
                            ))}
                        </Select>
                        {errors.country && (
                            <FormErrorMessage>{errors.country.message}</FormErrorMessage>
                        )}
                    </FormControl>
                    <FormControl id="password" isInvalid={!!errors.password}>
                        <FormLabel htmlFor="password" srOnly>
                            Password
                        </FormLabel>
                        <InputGroup>
                            <Input
                                id="password"
                                {...register("password", passwordRules())}
                                placeholder="Password"
                                type={showPassword ? "text" : "password"}
                                autoComplete="new-password"
                            />
                            <InputRightElement>
                                <IconButton
                                    aria-label={showPassword ? "Hide password" : "Show password"}
                                    icon={showPassword ? <FiEyeOff /> : <FiEye />}
                                    variant="ghost"
                                    size="sm"
                                    onClick={setShowPassword.toggle}
                                />
                            </InputRightElement>
                        </InputGroup>
                        {errors.password && (
                            <FormErrorMessage>{errors.password.message}</FormErrorMessage>
                        )}
                    </FormControl>
                    <FormControl id="acknowledged" isInvalid={!!errors.acknowledged}>
                        <Checkbox
                            {...register("acknowledged", {
                                required: "Please confirm you have read the privacy notice",
                            })}
                        >
                            <Text fontSize="sm">
                                By signing up, you acknowledge that you have read the{" "}
                                <Link href={PRIVACY_URL} isExternal color="blue.500">
                                    privacy notice
                                </Link>
                                .
                            </Text>
                        </Checkbox>
                        {errors.acknowledged && (
                            <FormErrorMessage>{errors.acknowledged.message}</FormErrorMessage>
                        )}
                    </FormControl>
                    <Button variant="primary" type="submit" isLoading={isSubmitting}>
                        Sign Up
                    </Button>
                    <Text>
                        Already have an account?{" "}
                        <Link as={RouterLink} to="/login" color="blue.500">
                            Log In
                        </Link>
                    </Text>
                </Container>
            </Flex>
        </>
    )
}

export default SignUp
